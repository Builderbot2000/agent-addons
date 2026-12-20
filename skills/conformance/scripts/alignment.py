#!/usr/bin/env python3
"""Project Alignment Standard v1.2 — local audit, rendering, Briefing and scaffolding.

brief and probe need the Briefing library, tools/briefing.py in the Briefing
store (fetched by `store`, or $ALIGNMENT_TOOLS); audit, render and init do not.

Usage:
  alignment.py audit  [REPO] [--json]
  alignment.py render [REPO] [IDS...]
  alignment.py probe  [REPO] [--no-push]
  alignment.py brief  [REPO] [--tracker FILE] [--no-probe] [--no-push]
  alignment.py store  [REPO] [--json]
  alignment.py init   [REPO] --profile P --project KEY [--site HOST]
                      [--traits a,b] [--flows x,y]

Standard 1.1+ diagrams are D2 sources (<id>.d2) with a committed rendered SVG;
`render` runs the d2 CLI on them. Standard 1.0 diagrams are hand-drawn SVGs.

`audit` runs the repo-side checks (items 1-8, 13-16, 18). Tracker items 9-12
and 17 are returned as "pending" with the tracker details so the caller can
check them through the tracker connector; item 18's tracker freshness is also
left to the caller (see "briefing" in the JSON output).

`store` clones or updates the Briefing store and prints its root (where shared
tooling such as tools/jira_to_tracker.py lives) and this project's folder.
`probe` runs the service health checks and records them in the Briefing store.
`brief` builds the Briefing (briefing.json, BRIEFING.md, briefing.html) from the
manifest, diagrams, health results and a tracker snapshot (alignment.tracker/1
JSON), and writes it to the store. `init` never overwrites existing files.
"""
import argparse
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("PyYAML is required: pip install pyyaml")

sys.modules.setdefault("alignment", sys.modules[__name__])
# The Briefing library (briefing.py) lives in the Briefing store's tools/ folder,
# not in this skill: brief and probe load it from the store clone (load_briefing).
# audit, init and render run without it.
B = None

KNOWN_STANDARDS = {"1.0", "1.1", "1.2"}
CURRENT_STANDARD = "1.2"
D2_ARGS = ["--layout", "elk", "--pad", "40", "--theme", "0"]
# Seconds an SVG may trail its .d2 source (checkouts write files a moment apart).
MTIME_SLACK = 2
PROFILES = {"service", "frontend", "library", "cli"}
TRAITS = {"persistent-data", "entity-lifecycle"}
ADAPTERS = {"jira"}
BASELINE = {
    "service": ["context", "containers", "deployment"],
    "frontend": ["context", "containers", "deployment"],
    "library": ["context", "containers"],
    "cli": ["context"],
}
NEEDS_FLOWS = {"service", "frontend"}
TRAIT_ADDS = {"persistent-data": ["data-model"]}
EXEMPT_PATTERNS = [
    r"readme\.front-door",
    r"diagram\.[a-z0-9][a-z0-9-]*",
    r"service\.[A-Za-z0-9_.-]+\.depicted",
    r"jira\.(epic-template|hierarchy|implementation-record|milestones)",
    r"project\.commands",
    r"service\.[A-Za-z0-9_.-]+\.health",
    r"briefing",
]
SECRET_PATTERNS = [
    ("OpenAI/Anthropic-style key", r"\bsk-[A-Za-z0-9_-]{16,}"),
    ("GitHub token", r"\b(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}|\bgithub_pat_[A-Za-z0-9_]{20,}"),
    ("GitLab token", r"\bglpat-[A-Za-z0-9_-]{16,}"),
    ("Slack token", r"\bxox[abposr]-[A-Za-z0-9-]{10,}"),
    ("AWS access key", r"\b(AKIA|ASIA)[0-9A-Z]{16}\b"),
    ("Google API key", r"\bAIza[0-9A-Za-z_-]{30,}"),
    ("Stripe key", r"\b(sk|rk)_(live|test)_[A-Za-z0-9]{16,}"),
    ("Private key", r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    ("JWT", r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    ("Credentials in URL", r"[a-z][a-z0-9+.-]*://[^\s/:@]+:[^\s/@]+@"),
]

PASS, TBD, FAIL, EXEMPT, NA = "pass", "tbd", "fail", "exempt", "not-checked"

# The collective Briefing store every project writes to unless its manifest names another.
DEFAULT_BRIEFING_REPO = "https://github.com/holonarchic/projects.git"
ICON = {PASS: "✅", TBD: "🟡", FAIL: "❌", EXEMPT: "➖", NA: "⚪", "pending": "⏳"}
RANK = {PASS: 0, EXEMPT: 0, NA: 1, TBD: 2, FAIL: 3}

ITEMS = {
    1: "Manifest valid",
    2: "README front door",
    3: "Services well-formed",
    4: "No secrets",
    5: "Required diagrams present",
    6: "Diagram status",
    7: "Diagram currency",
    8: "Services depicted",
    9: "Jira reachable",
    10: "Epic template",
    11: "Hierarchy",
    12: "Implementation record",
    13: "Exemption reasons",
    14: "Project summary",
    15: "Health declared",
    16: "Services stable",
    17: "Milestones",
    18: "Briefing current",
}
LAST_ITEM = max(ITEMS)


def is_tbd(v):
    return isinstance(v, str) and v.strip().upper() == "TBD"


# ---- manifest rules shared with briefing.py ------------------------------------
# Kept here so audit (items 14, 15) and `store` work without the store's
# briefing.py. They must match the copies in <store>/tools/briefing.py.
PROJECT_STATUSES = {"active", "paused", "maintenance", "archived"}
STORES = {"git", "folder", "local"}
RESERVED_STORES = {"branch", "s3"}


def health_spec(svc):
    """(kind, target, error). kind: url | status_page | none | tbd | None."""
    h = svc.get("health")
    if h is None:
        return None, None, "health missing"
    if is_tbd(h):
        return "tbd", None, None
    if not isinstance(h, dict):
        return None, None, "health must be a mapping with url, status_page or none"
    for kind in ("url", "status_page", "none"):
        if kind in h:
            v = h[kind]
            if is_tbd(v):
                return "tbd", None, None
            if not isinstance(v, str) or not v.strip():
                return None, None, f"health.{kind} must be a non-empty string" + (" (the reason)" if kind == "none" else "")
            if kind != "none" and not re.match(r"https?://", v):
                return None, None, f"health.{kind} must be an http(s) URL"
            return kind, v.strip(), None
    return None, None, "health needs url, status_page or none"


def store_config_problem(m):
    """(status, message) for a bad or TBD briefing config, else None."""
    if "briefing" not in m:
        return "fail", "briefing: missing (standard section H)"
    b = m.get("briefing")
    if is_tbd(b):
        return "tbd", "briefing: TBD"
    if not isinstance(b, dict):
        return "fail", "briefing: must be a mapping"
    kind = b.get("store")
    if kind in (None, ""):
        return "fail", "briefing.store: missing"
    if is_tbd(kind):
        return "tbd", "briefing.store: TBD"
    if kind in RESERVED_STORES:
        return "fail", f"briefing.store: {kind!r} is reserved for a later version (use git, folder or local)"
    if kind not in STORES:
        return "fail", f"briefing.store: must be one of {', '.join(sorted(STORES))}"
    need = {"git": "repo", "folder": "dir"}.get(kind)
    if need:
        v = b.get(need)
        if v in (None, ""):
            return "fail", f"briefing.{need}: required for store {kind}"
        if is_tbd(v):
            return "tbd", f"briefing.{need}: TBD"
    if is_tbd(b.get("path")):
        return "tbd", "briefing.path: TBD"
    return None


# ---- store location and the briefing.py loader ------------------------------
def store_location(repo, m):
    """Where the store is, without briefing.py: dict(kind, url, clone, root, dir).
    Mirrors briefing.Store's paths; assumes store_config_problem(m) is None."""
    import hashlib
    import os
    b = m.get("briefing") if isinstance(m.get("briefing"), dict) else {}
    repo = Path(repo)
    kind = b.get("store")
    path = str(b.get("path") or repo.name).strip("/\\")
    loc = {"kind": kind, "path": path, "url": None, "clone": None}
    if kind == "local":
        loc["dir"] = repo / ".alignment" / "state"
        loc["root"] = None  # a local store holds no shared tools
    elif kind == "folder":
        loc["dir"] = Path(os.path.expanduser(str(b["dir"]))) / path
        loc["root"] = loc["dir"].parent
    else:  # git
        url = str(b["repo"])
        name = re.sub(r"\.git$", "", url.rstrip("/").rsplit("/", 1)[-1].rsplit(":", 1)[-1]) or "store"
        slug = f"{re.sub(r'[^A-Za-z0-9_-]+', '-', name)}-{hashlib.sha256(url.encode('utf-8')).hexdigest()[:8]}"
        clone = Path(os.path.expanduser(str(b.get("clone") or Path("~") / ".alignment" / "stores" / slug)))
        loc.update(url=url, clone=clone, root=clone, dir=clone / path)
    return loc


def prepare_store(loc):
    """Clone or fast-forward a git store, create the project folder. Raises SystemExit."""
    if loc["kind"] == "git":
        clone = loc["clone"]
        if not (clone / ".git").exists():
            clone.parent.mkdir(parents=True, exist_ok=True)
            r = subprocess.run(["git", "clone", "--quiet", loc["url"], str(clone)], capture_output=True, text=True)
            if r.returncode != 0:
                sys.exit(f"Briefing store not usable: cannot clone {loc['url']}: {(r.stderr or r.stdout).strip()}"
                         " (needs access to the store repo)")
        elif git(clone, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")[0] == 0:
            rc, _, err = git(clone, "pull", "--ff-only", "--quiet")
            if rc != 0:
                sys.exit(f"Briefing store not usable: cannot update the store clone {clone}: {err}")
    loc["dir"].mkdir(parents=True, exist_ok=True)


def briefing_path(loc):
    """Path to briefing.py: $ALIGNMENT_TOOLS/briefing.py if set, else <store root>/tools/."""
    import os
    env = os.environ.get("ALIGNMENT_TOOLS")
    if env:
        return Path(os.path.expanduser(env)) / "briefing.py"
    return loc["root"] / "tools" / "briefing.py" if loc.get("root") else None


def try_briefing(repo, m):
    """(module, None) or (None, reason). Never clones or writes."""
    global B
    if B is not None:
        return B, None
    loc = store_location(repo, m)
    f = briefing_path(loc)
    if f is None:
        return None, "briefing tools not found: a local store has no tools/ folder (set ALIGNMENT_TOOLS to a folder holding briefing.py)"
    if not f.is_file():
        repo_hint = loc["url"] or "the store"
        return None, f"briefing tools not found at {f}; run `alignment.py store` first (needs access to {repo_hint})"
    import importlib.util
    spec = importlib.util.spec_from_file_location("briefing", f)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["briefing"] = mod
    try:
        spec.loader.exec_module(mod)
    except Exception as e:  # a broken tools/briefing.py must not crash audit
        sys.modules.pop("briefing", None)
        return None, f"briefing tools at {f} failed to load: {e}"
    B = mod
    return B, None


def load_briefing(repo, m):
    """briefing.py for brief/probe, or exit with the reason."""
    mod, why = try_briefing(repo, m)
    if mod is None:
        sys.exit(why)
    return mod


def contains_tbd(v):
    if is_tbd(v):
        return True
    if isinstance(v, dict):
        return any(contains_tbd(x) for x in v.values())
    if isinstance(v, list):
        return any(contains_tbd(x) for x in v)
    return False


class Item:
    def __init__(self, num):
        self.num, self.status, self.details = num, PASS, []

    def mark(self, status, detail=None):
        if RANK[status] > RANK[self.status]:
            self.status = status
        if detail:
            self.details.append(f"{ICON[status]} {detail}")

    def set(self, status, detail=None):
        self.status = status
        if detail:
            self.details.append(detail)


def git(repo, *args):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def read_metadata(path):
    """Metadata from a .d2 source (comment line) or a 1.0 hand-drawn .svg."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        return None, f"unreadable: {e}"
    if path.suffix == ".d2":
        m = re.search(r"^[ \t]*#[ \t]*alignment:[ \t]*(\{.*\})[ \t]*$", text, re.M)
        if not m:
            return None, "no '# alignment: {...}' metadata line"
        raw = m.group(1)
    else:
        m = re.search(r'<metadata[^>]*\bid=["\']alignment["\'][^>]*>(.*?)</metadata>', text, re.S)
        if not m:
            return None, 'no <metadata id="alignment"> block'
        raw = m.group(1).strip()
        raw = re.sub(r"^<!\[CDATA\[|\]\]>$", "", raw).strip()
    try:
        meta = json.loads(raw)
    except json.JSONDecodeError as e:
        return None, f"metadata is not valid JSON ({e.msg})"
    if not isinstance(meta, dict):
        return None, "metadata must be a JSON object"
    return meta, None


def validate_meta(meta, expected_id):
    errs = []
    if meta.get("id") != expected_id:
        errs.append(f'id is {meta.get("id")!r}, expected {expected_id!r}')
    if meta.get("status") not in ("current", "tbd"):
        errs.append("status must be 'current' or 'tbd'")
    for key in ("covers", "depicts"):
        v = meta.get(key)
        if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
            errs.append(f"{key} must be a list of strings")
    if meta.get("status") == "current":
        if not isinstance(meta.get("drawn_at"), str) or not meta["drawn_at"].strip():
            errs.append("drawn_at (commit sha) is required when status is current")
        if not meta.get("covers"):
            errs.append("covers must not be empty when status is current")
    return errs


def uses_d2(m):
    return str(m.get("standard", "")).strip() != "1.0"


def diagram_files(ddir, d2):
    """Diagram sources in the folder: .d2 (skipping _-prefixed includes) or .svg."""
    if not ddir.is_dir():
        return []
    if d2:
        return [f for f in sorted(ddir.glob("*.d2")) if not f.name.startswith("_")]
    return sorted(ddir.glob("*.svg"))


def check_render(src):
    """For a current D2 diagram: its SVG must exist and be no older than the source."""
    svg = src.with_suffix(".svg")
    if not svg.exists():
        return f"no rendered {svg.name} (run: alignment.py render)"
    if svg.stat().st_mtime + MTIME_SLACK < src.stat().st_mtime:
        return f"{svg.name} is older than {src.name} (re-render: alignment.py render)"
    return None


def required_diagrams(m):
    profile = m.get("profile")
    req = list(BASELINE.get(profile, []))
    for t in m.get("traits") or []:
        req += TRAIT_ADDS.get(t, [])
    flows = (m.get("diagrams") or {}).get("flows") or []
    if profile in NEEDS_FLOWS:
        req += [f"sequence-{f}" for f in flows if isinstance(f, str) and not is_tbd(f)]
    needs_state = "entity-lifecycle" in (m.get("traits") or [])
    return req, needs_state


def audit(repo):
    repo = Path(repo).resolve()
    items = {n: Item(n) for n in ITEMS}
    result = {"repo": str(repo), "items": items, "tracker": None, "exempt": {}, "briefing": None}

    def skip(nums, why):
        for n in nums:
            items[n].set(NA, why)

    # ---- 1. Manifest -------------------------------------------------------
    mpath = repo / ".alignment.yml"
    if not mpath.exists():
        items[1].set(FAIL, "❌ .alignment.yml not found at repo root")
        skip(range(2, LAST_ITEM + 1), "manifest missing")
        return result
    try:
        m = yaml.safe_load(mpath.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        items[1].set(FAIL, f"❌ .alignment.yml is not valid YAML: {e}")
        skip(range(2, LAST_ITEM + 1), "manifest unreadable")
        return result
    if not isinstance(m, dict):
        items[1].set(FAIL, "❌ .alignment.yml must be a mapping")
        skip(range(2, LAST_ITEM + 1), "manifest unreadable")
        return result

    i1 = items[1]
    std = str(m.get("standard", "")).strip() if m.get("standard") is not None else ""
    if not std:
        i1.mark(FAIL, "standard: missing")
    elif std not in KNOWN_STANDARDS:
        i1.mark(FAIL, f"standard: unknown version {std!r} (known: {', '.join(sorted(KNOWN_STANDARDS))})")
    profile = m.get("profile")
    if is_tbd(profile):
        i1.mark(TBD, "profile: TBD")
    elif profile not in PROFILES:
        i1.mark(FAIL, f"profile: must be one of {', '.join(sorted(PROFILES))}")
    traits = m.get("traits") or []
    if not isinstance(traits, list):
        i1.mark(FAIL, "traits: must be a list")
        traits = []
    for t in traits:
        if t not in TRAITS:
            i1.mark(FAIL, f"traits: unknown trait {t!r}")
    tracker = m.get("tracker")
    if not isinstance(tracker, dict):
        i1.mark(FAIL, "tracker: missing")
        tracker = {}
    for k in ("service", "adapter", "project"):
        v = tracker.get(k)
        if v in (None, ""):
            i1.mark(FAIL, f"tracker.{k}: missing")
        elif is_tbd(v):
            i1.mark(TBD, f"tracker.{k}: TBD")
    if tracker.get("adapter") and not is_tbd(tracker.get("adapter")) and tracker["adapter"] not in ADAPTERS:
        i1.mark(FAIL, f"tracker.adapter: unsupported {tracker['adapter']!r}")
    dconf = m.get("diagrams") or {}
    if not isinstance(dconf, dict):
        i1.mark(FAIL, "diagrams: must be a mapping")
        dconf = {}
    flows = dconf.get("flows")
    if profile in NEEDS_FLOWS:
        if not flows:
            i1.mark(FAIL, f"diagrams.flows: required for profile {profile} (1-3 flow slugs)")
        elif not isinstance(flows, list):
            i1.mark(FAIL, "diagrams.flows: must be a list")
        elif any(is_tbd(f) for f in flows):
            i1.mark(TBD, "diagrams.flows: TBD")
        elif not 1 <= len(flows) <= 3:
            i1.mark(FAIL, "diagrams.flows: must list 1-3 flows")
    services = m.get("services")
    if not isinstance(services, list) or not services:
        i1.mark(FAIL, "services: missing or empty")
    exempt_list = m.get("exempt") or []
    if not isinstance(exempt_list, list):
        i1.mark(FAIL, "exempt: must be a list")
        exempt_list = []
    if i1.status == FAIL:
        skip(range(2, LAST_ITEM + 1), "manifest invalid (item 1)")
        return result

    exempt = {}
    for e in exempt_list:
        if isinstance(e, dict) and e.get("item"):
            exempt[str(e["item"])] = str(e.get("reason") or "").strip()
    result["exempt"] = exempt
    result["tracker"] = {
        "service": tracker.get("service"),
        "adapter": tracker.get("adapter"),
        "project": tracker.get("project"),
    }
    svc_by_id = {}
    if isinstance(services, list):
        for s in services:
            if isinstance(s, dict) and s.get("id"):
                svc_by_id.setdefault(s["id"], s)
    tsvc = svc_by_id.get(tracker.get("service"))
    if tsvc:
        result["tracker"]["service_entry"] = tsvc

    # ---- 2. README front door ---------------------------------------------
    i2 = items[2]
    dpath_str = str(dconf.get("path") or "docs/diagrams").strip("/")
    if "readme.front-door" in exempt:
        i2.set(EXEMPT, exempt["readme.front-door"])
    else:
        readmes = [p for p in repo.iterdir() if p.is_file() and p.name.lower().startswith("readme")]
        if not readmes:
            i2.set(FAIL, "❌ no README at repo root")
        else:
            text = readmes[0].read_text(encoding="utf-8", errors="replace")
            key = str(tracker.get("project") or "")
            urls = re.findall(r"https?://[^\s)>\]]+", text)
            if is_tbd(key):
                i2.mark(TBD, "tracker.project is TBD, cannot check the Jira link")
            elif not any(key and key in u for u in urls):
                if tsvc and contains_tbd(tsvc.get("links")) and key in text:
                    i2.mark(TBD, f"Jira project {key} named, link TBD (tracker service link is TBD)")
                else:
                    i2.mark(FAIL, f"no link to the Jira project ({key}) in {readmes[0].name}")
            if dpath_str not in text.replace("\\", "/"):
                i2.mark(FAIL, f"no link to the diagram folder ({dpath_str}) in {readmes[0].name}")

    # ---- 3. Services well-formed -------------------------------------------
    i3 = items[3]
    seen = set()
    for idx, s in enumerate(services or []):
        label = f"services[{idx}]"
        if not isinstance(s, dict):
            i3.mark(FAIL, f"{label}: must be a mapping")
            continue
        sid = s.get("id")
        if sid:
            label = f"service {sid!r}"
            if sid in seen:
                i3.mark(FAIL, f"{label}: duplicate id")
            seen.add(sid)
        for k in ("id", "kind", "purpose"):
            v = s.get(k)
            if v in (None, "") or (isinstance(v, str) and not v.strip()):
                i3.mark(FAIL, f"{label}: {k} missing")
            elif is_tbd(v):
                i3.mark(TBD, f"{label}: {k} is TBD")
        extra = [k for k, v in s.items() if k not in ("id", "kind", "purpose") and contains_tbd(v)]
        if extra:
            i3.mark(TBD, f"{label}: TBD in {', '.join(extra)}")
    ts = tracker.get("service")
    if ts and not is_tbd(ts) and ts not in svc_by_id:
        i3.mark(FAIL, f"tracker.service {ts!r} does not match any services[].id")

    # ---- 4. No secrets -----------------------------------------------------
    i4 = items[4]

    def scan(node, path):
        if isinstance(node, dict):
            for k, v in node.items():
                scan(v, f"{path}.{k}" if path else str(k))
        elif isinstance(node, list):
            for n, v in enumerate(node):
                scan(v, f"{path}[{n}]")
        elif isinstance(node, str):
            for name, pat in SECRET_PATTERNS:
                if re.search(pat, node):
                    i4.mark(FAIL, f"{path}: looks like a {name} — move it behind secret_ref")
                    break

    scan(m, "")
    raw_text = mpath.read_text(encoding="utf-8")
    for line in raw_text.splitlines():
        if line.lstrip().startswith("#"):
            for name, pat in SECRET_PATTERNS:
                if re.search(pat, line):
                    i4.mark(FAIL, f"a comment looks like a {name}")
                    break

    # ---- 5/6. Diagrams present & status ------------------------------------
    i5, i6, i7, i8 = items[5], items[6], items[7], items[8]
    ddir = repo / dpath_str
    req, needs_state = required_diagrams(m)
    d2 = uses_d2(m)
    ext = ".d2" if d2 else ".svg"
    all_meta = {}
    for f in diagram_files(ddir, d2):
        meta, err = read_metadata(f)
        if meta is not None:
            all_meta[f.stem] = meta
    current = {}

    def accept(did, f, meta):
        if meta["status"] == "tbd":
            i6.mark(TBD, f"{did}: status tbd")
            return
        if d2:
            err = check_render(f)
            if err:
                i5.mark(FAIL, f"{did}: {err}")
                return
        current[did] = meta

    for did in req:
        ex = exempt.get(f"diagram.{did}")
        if ex is not None:
            i5.details.append(f"➖ {did}: exempt ({ex or 'no reason'})")
            continue
        f = ddir / f"{did}{ext}"
        if not f.exists():
            hint = " — only a hand-drawn SVG; standard 1.1 needs a D2 source" if d2 and f.with_suffix(".svg").exists() else ""
            i5.mark(FAIL, f"{did}: missing ({f.relative_to(repo).as_posix()}){hint}")
            continue
        meta, err = read_metadata(f)
        if err:
            i5.mark(FAIL, f"{did}: {err}")
            continue
        errs = validate_meta(meta, did)
        if errs:
            i5.mark(FAIL, f"{did}: " + "; ".join(errs))
            continue
        accept(did, f, meta)
    if needs_state:
        if "diagram.state" in exempt:
            i5.details.append(f"➖ state-*: exempt ({exempt['diagram.state'] or 'no reason'})")
        else:
            states = [f for f in diagram_files(ddir, d2) if f.stem.startswith("state-")]
            if not states:
                i5.mark(FAIL, "state-<entity>: at least one required (trait entity-lifecycle)")
            for f in states:
                meta, err = read_metadata(f)
                errs = [err] if err else validate_meta(meta, f.stem)
                if errs:
                    i5.mark(FAIL, f"{f.stem}: " + "; ".join(errs))
                else:
                    accept(f.stem, f, meta)
    if profile in NEEDS_FLOWS and any(is_tbd(x) for x in (flows or [])):
        i5.mark(TBD, "sequence diagrams: flows are TBD")
    if profile and is_tbd(profile):
        i5.mark(TBD, "profile is TBD, required set unknown")
    if not req and not needs_state:
        i5.set(NA, "no required diagrams")
    if i5.status == FAIL and i6.status == PASS:
        i6.details.append("only diagrams present with valid metadata were checked")

    # ---- 7. Diagram currency -----------------------------------------------
    rc, _, _ = git(repo, "rev-parse", "--is-inside-work-tree")
    if rc != 0:
        i7.set(NA, "not a git repository")
    elif not current:
        i7.set(NA, "no diagrams with status current to check")
    else:
        for did, meta in current.items():
            sha = meta["drawn_at"].strip()
            rc, full, _ = git(repo, "rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}")
            if rc != 0:
                i7.mark(FAIL, f"{did}: drawn_at {sha} is not a commit in this repo")
                continue
            specs = [f":(glob){c}" for c in meta["covers"]]
            rc, out, err = git(repo, "log", "--format=%h %s", f"{full}..HEAD", "--", *specs)
            if rc != 0:
                i7.mark(FAIL, f"{did}: git log failed: {err}")
            elif out:
                commits = out.splitlines()
                i7.mark(FAIL, f"{did}: stale — {len(commits)} commit(s) touched covered paths since {sha[:7]} (latest: {commits[0]})")
            else:
                _, dirty, _ = git(repo, "status", "--porcelain", "--", *specs)
                note = " (uncommitted changes in covered paths)" if dirty else ""
                i7.details.append(f"✅ {did}: current as of {sha[:7]}{note}")

    # ---- 8. Services depicted ----------------------------------------------
    depicted = set()
    for meta in all_meta.values():
        if isinstance(meta.get("depicts"), list):
            depicted.update(x for x in meta["depicts"] if isinstance(x, str))
    for sid in svc_by_id:
        key = f"service.{sid}.depicted"
        if key in exempt:
            i8.details.append(f"➖ {sid}: exempt ({exempt[key] or 'no reason'})")
        elif sid not in depicted:
            if i6.status == TBD:
                i8.mark(TBD, f"{sid}: not depicted yet (diagrams still TBD)")
            else:
                i8.mark(FAIL, f"{sid}: not in any diagram's depicts")
    unknown = sorted(depicted - set(svc_by_id))
    if unknown:
        i8.details.append(f"note: depicts lists undeclared service ids: {', '.join(unknown)}")

    # ---- 9-12. Tracker (checked by the caller) -----------------------------
    for n in (9, 10, 11, 12):
        items[n].set("pending", "check through the tracker connector")
    for n, key in ((10, "jira.epic-template"), (11, "jira.hierarchy"), (12, "jira.implementation-record")):
        if key in exempt:
            items[n].details = []
            items[n].set(EXEMPT, exempt[key] or "no reason")
    if is_tbd(tracker.get("project")):
        for n in (9, 10, 11, 12):
            if items[n].status == "pending":
                items[n].set(NA, "tracker.project is TBD")

    # ---- 13. Exemption reasons ---------------------------------------------
    i13 = items[13]
    for e in exempt_list:
        if not isinstance(e, dict) or not e.get("item"):
            i13.mark(FAIL, f"exemption without an item: {e!r}")
            continue
        it = str(e["item"])
        if not str(e.get("reason") or "").strip():
            i13.mark(FAIL, f"{it}: reason missing")
        elif is_tbd(e.get("reason")):
            i13.mark(TBD, f"{it}: reason is TBD")
        if not any(re.fullmatch(p, it) for p in EXEMPT_PATTERNS):
            i13.details.append(f"note: {it} is not a recognised exemption id")
    if not exempt_list:
        i13.details.append("no exemptions declared")

    # ---- 14-18. Standard 1.2 ------------------------------------------------
    if std != "1.2":
        skip(range(14, LAST_ITEM + 1), f"standard {std} (items 14-18 apply from 1.2)")
        return result
    check_summary(m, items[14], exempt)
    check_health_declared(services or [], items[15], exempt)
    store, store_err = open_store(repo, m, exempt)
    check_health(services or [], store, store_err, items[16], exempt)
    i17 = items[17]
    if "jira.milestones" in exempt:
        i17.set(EXEMPT, exempt["jira.milestones"] or "no reason")
    elif is_tbd(tracker.get("project")):
        i17.set(NA, "tracker.project is TBD")
    else:
        i17.set("pending", "check through the tracker connector")
    result["briefing"] = check_briefing(repo, m, store, store_err, items[18], exempt)
    return result


# ---- 1.2 checks -----------------------------------------------------------
def check_summary(m, it, exempt):
    for key in ("summary", "status"):
        v = m.get(key)
        if v in (None, "") or (isinstance(v, str) and not v.strip()):
            it.mark(FAIL, f"{key}: missing")
        elif is_tbd(v):
            it.mark(TBD, f"{key}: TBD")
        elif key == "status" and v not in PROJECT_STATUSES:
            it.mark(FAIL, f"status: must be one of {', '.join(sorted(PROJECT_STATUSES))}")
    if "project.commands" in exempt:
        it.details.append(f"➖ commands: exempt ({exempt['project.commands'] or 'no reason'})")
        return
    cmds = m.get("commands")
    if cmds is None:
        it.mark(FAIL, "commands: missing (map of name → command)")
    elif is_tbd(cmds):
        it.mark(TBD, "commands: TBD")
    elif not isinstance(cmds, dict) or not cmds:
        it.mark(FAIL, "commands: must be a non-empty map of name → command")
    else:
        tbd = [k for k, v in cmds.items() if is_tbd(v)]
        if tbd:
            it.mark(TBD, f"commands TBD: {', '.join(map(str, tbd))}")


def check_health_declared(services, it, exempt):
    for s in services:
        if not isinstance(s, dict) or not s.get("id"):
            continue
        key = f"service.{s['id']}.health"
        if key in exempt:
            it.details.append(f"➖ {s['id']}: exempt ({exempt[key] or 'no reason'})")
            continue
        kind, _, err = health_spec(s)
        if err:
            it.mark(FAIL, f"{s['id']}: {err}")
        elif kind == "tbd":
            it.mark(TBD, f"{s['id']}: health TBD")


def open_store(repo, m, exempt):
    """(Store or None, error (status, message) or None)."""
    if "briefing" in exempt:
        return None, (EXEMPT, exempt["briefing"] or "no reason")
    prob = store_config_problem(m)
    if prob:
        return None, prob
    mod, why = try_briefing(repo, m)
    if mod is None:
        return None, (NA, why)
    try:
        store = B.Store(repo, m)
    except (B.StoreError, KeyError) as e:
        return None, (FAIL, str(e))
    err = store.reachable()
    if err:
        return store, (FAIL, err)
    return store, None


def check_health(services, store, store_err, it, exempt):
    if store_err:
        it.set(NA, f"Briefing store not available ({store_err[1]})")
        return
    health = store.read_json("health.json")
    if not health:
        it.set(FAIL, f"❌ no health checks recorded (run: alignment.py probe)")
        return
    hs = health.get("services") or {}
    for s in services:
        if not isinstance(s, dict) or not s.get("id") or f"service.{s['id']}.health" in exempt:
            continue
        kind, _, err = health_spec(s)
        if err or kind in ("tbd", "none"):
            continue
        state, detail, _ = B.health_state(hs.get(s["id"]))
        if state in ("stable",):
            it.details.append(f"✅ {s['id']}: {detail}")
        elif state == "flaky":
            it.details.append(f"✅ {s['id']}: flaky — {detail}")
        elif state == "degraded":
            it.mark(TBD, f"{s['id']}: degraded — {detail}")
        elif state == "unchecked" and (hs.get(s["id"]) or {}).get("blocked"):
            it.mark(NA, f"{s['id']}: {detail} (run alignment.py probe where the network allows it)")
        elif state == "unchecked":
            it.mark(FAIL, f"{s['id']}: never checked (run: alignment.py probe)")
        elif state == "stale":
            it.mark(FAIL, f"{s['id']}: check older than {B.MAX_CHECK_AGE_DAYS} days — {detail} (run: alignment.py probe)")
        else:
            it.mark(FAIL, f"{s['id']}: {state} — {detail}")


def check_briefing(repo, m, store, store_err, it, exempt):
    info = None
    if store_err:
        status, msg = store_err
        it.set(status, msg if status == EXEMPT else f"{ICON[status]} {msg}")
        return info
    info = {"store": store.describe(), "dir": str(store.dir), "root": str(store.root)}
    if store.kind == "local":
        rc, _, _ = git(repo, "check-ignore", "-q", ".alignment/state/briefing.json")
        if rc == 1:
            it.mark(FAIL, ".alignment/state/ is not gitignored (store local must stay out of git)")
    b = store.read_json("briefing.json")
    if not b:
        it.mark(FAIL, f"no Briefing in the store yet (run the brief mode)")
        return info
    info.update({"generated_at": b.get("generated_at"),
                 "tracker_fetched_at": (b.get("inputs") or {}).get("tracker_fetched_at"),
                 "tracker_max_updated": (b.get("inputs") or {}).get("tracker_max_updated"),
                 "needs_tracker_check": True})
    health = store.read_json("health.json")
    now = B.fingerprint(repo, all_diagram_sources(repo, m), health, None)
    reasons = B.fingerprint_diff(b.get("inputs"), now)
    if reasons:
        it.mark(FAIL, f"stale (built {b.get('generated_at')}): " + "; ".join(reasons) + " — rebuild with the brief mode")
    if not (b.get("inputs") or {}).get("tracker_fetched_at"):
        it.mark(TBD, "built without a tracker snapshot")
    if it.status == PASS:
        it.details.append(f"built {b.get('generated_at')} in {store.describe()}; tracker freshness: check through the connector")
    return info


def all_diagram_sources(repo, m):
    dpath = Path(repo) / str((m.get("diagrams") or {}).get("path") or "docs/diagrams")
    return diagram_files(dpath, uses_d2(m))


def diagram_states(repo, m):
    """One dict per diagram file (and per missing required diagram) for the Briefing."""
    repo = Path(repo)
    req, _ = required_diagrams(m)
    exempt = {str(e.get("item")) for e in (m.get("exempt") or []) if isinstance(e, dict)}
    d2 = uses_d2(m)
    in_git = git(repo, "rev-parse", "--is-inside-work-tree")[0] == 0
    out, seen = [], set()
    for f in all_diagram_sources(repo, m):
        seen.add(f.stem)
        meta, err = read_metadata(f)
        rec = {"id": f.stem, "required": f.stem in req or f.stem.startswith("state-"),
               "source": f.relative_to(repo).as_posix(), "drawn_at": None, "depicts": [], "note": None,
               "svg": f.with_suffix(".svg").relative_to(repo).as_posix() if f.with_suffix(".svg").exists() else None}
        errs = [err] if err else validate_meta(meta, f.stem)
        if errs:
            rec.update(state="invalid", note="; ".join(errs))
        elif meta["status"] == "tbd":
            rec.update(state="tbd", depicts=meta.get("depicts") or [])
        else:
            rec.update(drawn_at=meta["drawn_at"], depicts=meta.get("depicts") or [], state="current")
            r_err = check_render(f) if d2 else None
            if r_err:
                rec.update(state="stale", note=r_err)
            elif in_git:
                rc, full, _ = git(repo, "rev-parse", "--verify", "--quiet", f"{meta['drawn_at']}^{{commit}}")
                if rc != 0:
                    rec.update(state="invalid", note=f"drawn_at {meta['drawn_at']} is not a commit")
                else:
                    specs = [f":(glob){c}" for c in meta["covers"]]
                    _, log, _ = git(repo, "log", "--format=%h", f"{full}..HEAD", "--", *specs)
                    if log:
                        rec.update(state="stale", note=f"{len(log.splitlines())} commit(s) since drawn")
        out.append(rec)
    for did in req:
        if did not in seen and f"diagram.{did}" not in exempt:
            out.append({"id": did, "required": True, "state": "missing", "source": None, "svg": None,
                        "drawn_at": None, "depicts": [], "note": "required but not present"})
    return out


def render_report(result):
    out = [f"Alignment audit — {result['repo']}", ""]
    for n, it in result["items"].items():
        out.append(f"{ICON.get(it.status, '?')} {n:>2}. {ITEMS[n]}")
        for d in it.details:
            out.append(f"       {d}")
    t = result.get("tracker")
    if t:
        out += ["", f"Tracker: adapter={t['adapter']} project={t['project']} service={t['service']}"]
    return "\n".join(out)


def to_json(result):
    return {
        "repo": result["repo"],
        "tracker": result.get("tracker"),
        "exempt": result.get("exempt"),
        "briefing": result.get("briefing"),
        "items": [
            {"num": n, "name": ITEMS[n], "status": it.status, "details": it.details}
            for n, it in result["items"].items()
        ],
    }


# ---- render -------------------------------------------------------------
def find_d2():
    """d2 on PATH, else $D2_BIN, else the usual Windows install folders
    (a shell opened before the install has a stale PATH)."""
    import os
    found = shutil.which("d2")
    if found:
        return found
    cands = [os.environ.get("D2_BIN")]
    for base in (os.environ.get("LOCALAPPDATA"), os.environ.get("ProgramFiles")):
        if base:
            cands += [str(Path(base) / "Programs" / "D2" / "d2.exe"), str(Path(base) / "D2" / "d2.exe")]
    return next((c for c in cands if c and Path(c).is_file()), None)


def render(a):
    repo = Path(a.repo).resolve()
    mpath = repo / ".alignment.yml"
    m = yaml.safe_load(mpath.read_text(encoding="utf-8")) if mpath.exists() else {}
    m = m if isinstance(m, dict) else {}
    if not uses_d2(m):
        sys.exit("This project is on standard 1.0 (hand-drawn SVG); nothing to render.")
    exe = find_d2()
    if not exe:
        sys.exit("The d2 CLI is not installed: see https://d2lang.com/tour/install")
    ddir = repo / str((m.get("diagrams") or {}).get("path") or "docs/diagrams")
    files = diagram_files(ddir, True)
    if a.ids:
        files = [f for f in files if f.stem in a.ids]
        missing = sorted(set(a.ids) - {f.stem for f in files})
        if missing:
            sys.exit(f"No such diagram: {', '.join(missing)}")
    failed = 0
    for f in files:
        r = subprocess.run([exe, *D2_ARGS, f.name, f.with_suffix(".svg").name],
                           cwd=ddir, capture_output=True, text=True)
        if r.returncode == 0:
            print(f"rendered {f.with_suffix('.svg').relative_to(repo).as_posix()}")
        else:
            failed += 1
            print(f"FAILED {f.relative_to(repo).as_posix()}:\n{(r.stderr or r.stdout).strip()}")
    if not files:
        print("No .d2 diagrams found.")
    sys.exit(1 if failed else 0)


# ---- probe / brief ------------------------------------------------------
def load_manifest(repo):
    mpath = Path(repo) / ".alignment.yml"
    if not mpath.exists():
        sys.exit(f"No .alignment.yml in {repo}")
    m = yaml.safe_load(mpath.read_text(encoding="utf-8")) or {}
    if not isinstance(m, dict):
        sys.exit(".alignment.yml must be a mapping")
    return m


def ready_store(repo, m):
    """Clone/update the store, load its tools/briefing.py, return a briefing.Store."""
    prob = store_config_problem(m)
    if prob:
        sys.exit(f"Briefing store not usable: {prob[1]}")
    prepare_store(store_location(repo, m))
    load_briefing(repo, m)
    try:
        store = B.Store(repo, m)
        store.prepare(create=True)
    except (B.StoreError, KeyError) as e:
        sys.exit(f"Briefing store not usable: {e}")
    return store


def do_probe(repo, m, store):
    health = B.run_probes(m, store.read_json("health.json"))
    store.write_json("health.json", health)
    for sid, h in health["services"].items():
        state, detail, _ = B.health_state(h)
        print(f"{B.STATE_ICON.get(state, '?')} {sid}: {state} — {detail}")
    return health


def store_cmd(a):
    repo = Path(a.repo).resolve()
    m = load_manifest(repo)
    prob = store_config_problem(m)
    if prob:
        sys.exit(f"Briefing store not usable: {prob[1]}")
    loc = store_location(repo, m)  # no briefing.py needed: this is how it gets fetched
    prepare_store(loc)
    desc = f"git {loc['url']} → {loc['path']}/" if loc["kind"] == "git" else f"{loc['kind']} {loc['dir']}"
    root = loc["root"] if loc["root"] is not None else loc["dir"].parent
    bp = briefing_path(loc)
    info = {"store": desc, "root": str(root), "dir": str(loc["dir"]), "tools": str(root / "tools"),
            "briefing_tools": str(bp) + ("" if bp and bp.is_file() else " (missing)") if bp else "none (local store)"}
    if a.json:
        print(json.dumps(info, indent=2))
    else:
        print("\n".join(f"{k}: {v}" for k, v in info.items()))


def probe(a):
    repo = Path(a.repo).resolve()
    m = load_manifest(repo)
    store = ready_store(repo, m)
    do_probe(repo, m, store)
    try:
        print(store.publish(f"health: {store.path} {B.iso(B.now_utc())}", push=not a.no_push))
    except B.StoreError as e:
        sys.exit(str(e))


def recent_commits(repo, n=8):
    rc, out, _ = git(repo, "log", f"-{n}", "--format=%h%x1f%ad%x1f%s", "--date=short")
    if rc != 0 or not out:
        return []
    return [dict(zip(("sha", "date", "subject"), line.split("\x1f", 2))) for line in out.splitlines()]


def brief(a):
    repo = Path(a.repo).resolve()
    m = load_manifest(repo)
    if str(m.get("standard", "")).strip() != "1.2":
        sys.exit("The Briefing is part of standard 1.2: set standard: \"1.2\" in .alignment.yml first.")
    store = ready_store(repo, m)
    tracker = None
    if a.tracker:
        try:
            tracker = B.load_tracker(a.tracker)
        except ValueError as e:
            sys.exit(str(e))
        store.write_json("tracker.json", tracker)
    else:
        prev = store.read_json("tracker.json")
        if prev:
            try:
                tracker = B.validate_tracker(prev)
                print(f"Using the stored tracker snapshot from {tracker.get('fetched_at')}")
            except ValueError:
                tracker = None
    health = store.read_json("health.json")
    if not a.no_probe:
        health = do_probe(repo, m, store)
    r = audit(repo)
    audit_items = [i for i in to_json(r)["items"] if i["num"] != 18]
    diagrams = diagram_states(repo, m)
    b = B.build(repo, m, diagrams, health, tracker, audit_items, recent_commits(repo))
    b["inputs"] = B.fingerprint(repo, all_diagram_sources(repo, m), health, tracker)
    store.write_json("briefing.json", b)
    store.write("BRIEFING.md", B.render_markdown(b))
    store.write("briefing.html", B.render_html(b, repo))
    if hasattr(B, "save_diagrams"):   # lets the store's scheduled health refresh re-render on its own
        B.save_diagrams(b, repo, store.dir)
    print(f"Briefing written to {store.dir}")
    try:
        print(store.publish(f"briefing: {store.path} {b['generated_at']}", push=not a.no_push))
    except B.StoreError as e:
        sys.exit(str(e))


# ---- init ---------------------------------------------------------------
STYLE_D2 = """# Shared diagram styles — Project Alignment Standard style guide v1.1.
# Imported by every diagram with `...@_style`. Change colours here only.
classes: {
  system: {style: {fill: "#E8F0FE"; stroke: "#2F6FEB"; stroke-width: 2; border-radius: 10; font-color: "#1F2328"}}
  store: {shape: cylinder; style: {fill: "#E6F4EA"; stroke: "#1A7F37"; stroke-width: 2; font-color: "#1F2328"}}
  external: {style: {fill: "#FFFFFF"; stroke: "#8C959F"; stroke-width: 2; stroke-dash: 4; border-radius: 10; font-color: "#1F2328"}}
  actor: {shape: person; style: {fill: "#FFF4E5"; stroke: "#BC4C00"; stroke-width: 2; font-color: "#1F2328"}}
  boundary: {label.near: top-left; style: {fill: transparent; stroke: "#D0D7DE"; stroke-width: 2; stroke-dash: 4; border-radius: 14; font-size: 12; font-color: "#6E7781"}}
  entity: {shape: sql_table; style: {fill: "#E6F4EA"; stroke: "#FFFFFF"; font-color: "#1F2328"; font-size: 13}}
  queue: {shape: queue; style: {fill: "#F3E8FF"; stroke: "#8250DF"; stroke-width: 2; font-color: "#1F2328"}}
  attention: {style: {stroke: "#CF222E"; stroke-width: 2}}
  sync: {style: {stroke: "#57606A"; stroke-width: 2; font-size: 12}}
  async: {style: {stroke: "#57606A"; stroke-width: 2; stroke-dash: 4; font-size: 12}}
  title: {near: top-left; shape: text; style: {font-size: 18; bold: true; font-color: "#1F2328"}}
  sequence: {shape: sequence_diagram; style: {fill: transparent; stroke: transparent}}
  runs-on: {style: {stroke: "#57606A"; stroke-width: 2; stroke-dash: 2; font-size: 12}}
}
style.fill: "#FAFAF7"
"""

PLACEHOLDER_D2 = """# alignment: {meta}
...@_style

title: "{title}\\nTBD — not drawn yet" {{class: title}}

placeholder: "TBD — not drawn yet" {{class: boundary}}
"""

PLACEHOLDER_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 400" font-family="Inter, 'Segoe UI', system-ui, sans-serif">
<metadata id="alignment">{meta}</metadata>
<rect width="1200" height="400" fill="#FAFAF7"/>
<text x="40" y="62" font-size="22" font-weight="600" fill="#1F2328">{title}</text>
<rect x="40" y="100" width="1120" height="260" rx="14" fill="none" stroke="#D0D7DE" stroke-dasharray="4 4"/>
<text x="600" y="236" font-size="15" fill="#6E7781" text-anchor="middle">TBD — not drawn yet</text>
</svg>
"""


def manifest_text(a):
    traits = [t for t in (a.traits or "").split(",") if t]
    flows = [f for f in (a.flows or "").split(",") if f]
    site = a.site or "TBD"
    lines = [
        '# Project Alignment Standard manifest — see the conformance skill',
        f'standard: "{CURRENT_STANDARD}"',
        f"profile: {a.profile}",
        f"traits: [{', '.join(traits)}]",
        "",
        "summary: TBD",
        "status: active",
        "commands: TBD",
        "",
        "# Where the Briefing state lives (git | folder | local). See standard section H.",
        "briefing:",
        "  store: git",
        f"  repo: {a.briefing_repo}",
        f"  path: {Path(a.repo).resolve().name}",
        "",
        "tracker:",
        "  service: jira",
        "  adapter: jira",
        f"  project: {a.project}",
        "",
        "diagrams:",
        "  path: docs/diagrams",
    ]
    if a.profile in NEEDS_FLOWS:
        lines.append(f"  flows: [{', '.join(flows) if flows else 'TBD'}]")
    lines += [
        "",
        "# Every external dependency. Required: id, kind, purpose. All other fields are free-form.",
        "services:",
        "  - id: jira",
        "    kind: tracker",
        "    provider: Atlassian",
        "    purpose: Specs and implementation history",
        "    health: { status_page: \"https://jira-software.status.atlassian.com\" }",
        f"    links: {{ console: \"https://{site}/jira/software/projects/{a.project}\" }}" if site != "TBD"
        else "    links: { console: TBD }",
        "  - id: source-control",
        "    kind: source-control",
        "    provider: TBD",
        "    purpose: TBD",
        "    health: TBD",
        "",
        "exempt: []",
        "",
    ]
    return "\n".join(lines)


def init(a):
    repo = Path(a.repo).resolve()
    if a.profile not in PROFILES:
        sys.exit(f"--profile must be one of {', '.join(sorted(PROFILES))}")
    created, kept = [], []
    mpath = repo / ".alignment.yml"
    if mpath.exists():
        kept.append(".alignment.yml")
        m = yaml.safe_load(mpath.read_text(encoding="utf-8")) or {}
    else:
        mpath.write_text(manifest_text(a), encoding="utf-8")
        created.append(".alignment.yml")
        m = yaml.safe_load(mpath.read_text(encoding="utf-8"))
    dpath = repo / str((m.get("diagrams") or {}).get("path") or "docs/diagrams")
    dpath.mkdir(parents=True, exist_ok=True)
    req, needs_state = required_diagrams(m)
    d2 = uses_d2(m)
    ext = ".d2" if d2 else ".svg"
    if needs_state and not any(f.stem.startswith("state-") for f in diagram_files(dpath, d2)):
        req.append("state-TBD")
    if d2:
        style = dpath / "_style.d2"
        if style.exists():
            kept.append(style.relative_to(repo).as_posix())
        else:
            style.write_text(STYLE_D2, encoding="utf-8")
            created.append(style.relative_to(repo).as_posix())
    for did in req:
        f = dpath / f"{did}{ext}"
        if f.exists():
            kept.append(f.relative_to(repo).as_posix())
            continue
        meta = json.dumps({"id": did, "status": "tbd", "drawn_at": None, "covers": [], "depicts": []})
        tmpl = PLACEHOLDER_D2 if d2 else PLACEHOLDER_SVG
        f.write_text(tmpl.format(meta=meta, title=did), encoding="utf-8")
        created.append(f.relative_to(repo).as_posix())
    print("Created:\n  " + ("\n  ".join(created) if created else "(nothing)"))
    if kept:
        print("Kept existing:\n  " + "\n  ".join(kept))


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    pa = sub.add_parser("audit")
    pa.add_argument("repo", nargs="?", default=".")
    pa.add_argument("--json", action="store_true")
    pr = sub.add_parser("render")
    pr.add_argument("repo", nargs="?", default=".")
    pr.add_argument("ids", nargs="*")
    pp = sub.add_parser("probe")
    pp.add_argument("repo", nargs="?", default=".")
    pp.add_argument("--no-push", action="store_true")
    pb = sub.add_parser("brief")
    pb.add_argument("repo", nargs="?", default=".")
    pb.add_argument("--tracker", help="tracker snapshot (alignment.tracker/1 JSON)")
    pb.add_argument("--no-probe", action="store_true", help="reuse the stored health results")
    pb.add_argument("--no-push", action="store_true")
    ps = sub.add_parser("store")
    ps.add_argument("repo", nargs="?", default=".")
    ps.add_argument("--json", action="store_true")
    pi = sub.add_parser("init")
    pi.add_argument("repo", nargs="?", default=".")
    pi.add_argument("--profile", required=True)
    pi.add_argument("--project", required=True)
    pi.add_argument("--site")
    pi.add_argument("--traits")
    pi.add_argument("--flows")
    pi.add_argument("--briefing-repo", default=DEFAULT_BRIEFING_REPO,
                    help=f"collective Briefing store (git); default {DEFAULT_BRIEFING_REPO}")
    a = p.parse_args()
    if a.cmd == "audit":
        r = audit(a.repo)
        print(json.dumps(to_json(r), indent=2) if a.json else render_report(r))
    elif a.cmd == "render":
        render(a)
    elif a.cmd == "store":
        store_cmd(a)
    elif a.cmd == "probe":
        probe(a)
    elif a.cmd == "brief":
        brief(a)
    else:
        init(a)


if __name__ == "__main__":
    main()
