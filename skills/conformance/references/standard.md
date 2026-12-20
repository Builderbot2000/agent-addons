# Project Alignment Standard — v1.2

## Model

```
Jira (specs)  ──implemented by──▶  Code  ──drawn from──▶  Diagrams
        └──────────────┬───────────────────────────────────┘
                       ▼  (with the manifest and health checks)
                   Briefing  — derived, never edited by hand
```

Each layer is the source of truth for the one below it. Keep layers to a minimum:
no intermediate model files, no duplicated declarations. The Briefing (section H)
is a generated copy for reading, never a source.

The audit checks whether a project **has what this standard requires, in the
required form**. It is not a code-quality review and never judges the code.

---

## A. Manifest — `.alignment.yml` (repo root)

| Field | Required | Notes |
|---|---|---|
| `standard` | yes | Version of this standard, string: `"1.2"` (current), `"1.1"` (no Briefing; items 14–18 not checked) or `"1.0"` (also hand-drawn SVG diagrams, see section D) |
| `name` | no | Display name. Default: the repo folder name |
| `summary` | 1.2 | One paragraph: what the project is and why it exists |
| `status` | 1.2 | `active` \| `paused` \| `maintenance` \| `archived` |
| `commands` | 1.2 | Map of name → shell command, e.g. `dev`, `test`, `deploy` (section G) |
| `profile` | yes | `service` \| `frontend` \| `library` \| `cli` |
| `traits` | no | List of `persistent-data`, `entity-lifecycle`. Adds conditional diagrams |
| `tracker.service` | yes | The `id` of an entry in `services` |
| `tracker.adapter` | yes | `jira` (only adapter in v1) |
| `tracker.project` | yes | Jira project key. One Jira project per repo |
| `diagrams.path` | no | Default `docs/diagrams` |
| `diagrams.flows` | conditional | 1–3 critical-flow slugs; required when the profile needs sequence diagrams. Each flow requires `sequence-<flow>` |
| `services` | yes | List — the full vendor profile (section C) |
| `briefing` | 1.2 | Where the Briefing state is stored (section H) |
| `exempt` | no | List of `{ item, reason }` (section F) |

Any value written exactly as `TBD` marks that item as an acknowledged gap (🟡).

## B. README front door

`README.md` links to the Jira project and to the diagram folder. Links only;
it is not a source of truth. While the tracker service's link is `TBD`, naming the
project key in the README counts as 🟡 rather than ❌.

## C. Services

- Declare **every** external dependency: source control, CI, databases, caches,
  cloud hosts, third-party APIs, AI providers, self-hosted infrastructure, and the
  tracker itself.
- Required per entry: `id` (unique slug), `kind` (free text), `purpose` (one line).
- Every other field is free-form — any keys, any nesting. Nothing is validated
  against a fixed list.
- Never store secrets. Record where they live, e.g. `secret_ref: "env:DATABASE_URL"`
  or `secret_ref: "1password:Vault/Item"`.
- **Standard 1.2:** every entry has a `health` check, used to tell whether the
  connection is stable:

| Form | Check |
|---|---|
| `health: { url: "https://…" }` | HTTP GET; healthy on 2xx/3xx, or on any code listed in `expect: [200, 401]` |
| `health: { status_page: "https://status.vendor.com" }` | Reads `<url>/api/v2/status.json` (the common status-page format). `none` → healthy, `minor`/`maintenance` → degraded, `major`/`critical` → down |
| `health: { none: "reason" }` | Not checked (e.g. a local tool). The reason is required |

  Never put credentials in a health URL. `alignment.py probe` runs the checks and
  records the results in the Briefing store (`health.json`).

Suggested (not enforced) `kind` conventions: `source-control`, `ci-cd`, `tracker`,
`hosting`, `compute`, `database`, `cache`, `queue`, `storage`, `cdn`, `dns`,
`identity`, `payments`, `email`, `messaging`, `observability`, `analytics`, `ai`,
`secrets`, `registry`, `third-party-api`.

Suggested (not enforced) optional fields: `provider`, `product`, `environments`,
`region`, `tags`, `owner`, `plan`, `secret_ref`, `links` (`console`, `docs`,
`status`, `billing`), `notes`.

## D. Diagrams

- Written in **D2**, drawn **from the code**, following `style-guide.md`.
- The `.d2` file is the source of truth: `<diagrams.path>/<id>.d2`.
- Its rendered SVG is committed beside it: `<diagrams.path>/<id>.svg`. Render with
  `alignment.py render <repo>` (needs the `d2` CLI). Never edit the SVG by hand.
- Shared styling lives in `<diagrams.path>/_style.d2`, imported by every diagram.
  Files starting with `_` are not diagrams.
- Each `.d2` file carries its metadata as JSON on a comment line:

```d2
# alignment: {"id":"context","status":"current","drawn_at":"<commit sha>","covers":["src/**"],"depicts":["github","main-db"]}
```

| Key | Meaning |
|---|---|
| `id` | Must match the file name |
| `status` | `current` or `tbd` |
| `drawn_at` | Commit SHA of the code the diagram reflects (`null` while `tbd`) |
| `covers` | Code paths (git pathspecs/globs) the diagram depicts |
| `depicts` | Service ids shown in the diagram |

A `current` diagram also needs its rendered SVG, no older than its `.d2` source.
A `tbd` diagram needs only the `.d2` placeholder.

**Standard 1.0 (legacy).** A manifest with `standard: "1.0"` keeps the old form:
a hand-drawn `<id>.svg` with the metadata JSON in a `<metadata id="alignment">`
element. To migrate, write a `.d2` source for each diagram, render it, and set
`standard: "1.1"`.

**Required set** = profile baseline + trait additions + one `sequence-<flow>` per
flow − exemptions.

| Profile | Baseline |
|---|---|
| `service` | `context`, `containers`, `deployment`, `sequence-<flow>` |
| `frontend` | `context`, `containers`, `deployment`, `sequence-<flow>` |
| `library` | `context`, `containers` |
| `cli` | `context` |

| Trait | Adds |
|---|---|
| `persistent-data` | `data-model` |
| `entity-lifecycle` | at least one `state-<entity>` |

Diagram purposes:

- `context` — the system as one box, with its users and every external service.
- `containers` — deployable units, data stores, and how they talk.
- `deployment` — where each unit runs: hosts, regions, environments.
- `sequence-<flow>` — step-by-step interaction for one critical flow.
- `data-model` — entities and relationships of persisted data.
- `state-<entity>` — lifecycle states and transitions of one entity.

## E. Jira — specs and implementation history

Agile in style, not rigid.

| Type | Role | Must contain |
|---|---|---|
| Epic | Capability-level spec | Sections: **Problem**, **Outcome**, **Non-goals**, **Acceptance criteria**, **Decisions** |
| Story | User-visible increment, under an Epic | Description and acceptance criteria |
| Task | Technical work, under an Epic or Story (Bugs count as Tasks) | Description |
| Spike | Time-boxed research, under an Epic | The question; an outcome once Done |

If the Jira project has no Spike issue type, use a Task labelled `spike`.

**Implementation record** — every Done item has one of:

- Story/Task: a linked PR or commit (remote link or development panel), or a
  comment starting with `Implementation note:` (what was built, deviations from plan).
- Spike: a comment starting with `Outcome:` (finding or decision).

Decisions live in Jira — in the Epic's **Decisions** section or a Spike outcome.
Commit messages do not need ticket keys.

**Milestones** (standard 1.2) are Jira fix versions (releases). Every Epic that is
not Done is assigned to a fix version, or labelled `unscheduled`. The roadmap
orders milestones by release date.

## F. Exemptions

Any audit item may be exempted with a non-empty reason:

```yaml
exempt:
  - item: diagram.deployment
    reason: "Runs only locally"
  - item: service.eslint.depicted
    reason: "Dev-only tooling"
```

Exemption ids: `readme.front-door`, `diagram.<id>`, `service.<id>.depicted`,
`jira.epic-template`, `jira.hierarchy`, `jira.implementation-record`,
`project.commands`, `service.<id>.health`, `jira.milestones`, `briefing`.

## G. Project summary (standard 1.2)

`summary`, `status` and `commands` give the Briefing's Overview. `commands` lists
how to work on the project, not every script:

```yaml
summary: >
  Order-tracking API for the shop front end. Replaces the spreadsheet workflow.
status: active
commands:
  dev: npm run dev
  test: npm test
  deploy: "git push (CI deploys main to Fly)"
```

Any of them may be `TBD`.

## H. Briefing (standard 1.2)

The Briefing compresses the project into four views, generated by
`alignment.py brief` from the manifest, the diagrams, the health checks and a
tracker snapshot. It is never edited by hand.

| View | Content |
|---|---|
| **Overview** | Name, summary, status, profile, quick links; ops card (`commands`); service registry with purpose, links, secret location and connection stability; latest audit result |
| **Model** | Every rendered diagram on a pan-and-zoom canvas, with its currency (current / stale / TBD) |
| **Track** | Epic progress (done / in progress / to do), and the roadmap: milestones by date, with their Epics |
| **Plan** | Resume (in progress, recently done, next up, recent commits); Decisions (Epic decisions and Spike outcomes); Open threads (TBDs, open Spikes, blocked items, failing audit items) |

### State — vendor-agnostic

All state is plain JSON with a versioned `schema` key, written to the store:

| File | Schema | Content |
|---|---|---|
| `tracker.json` | `alignment.tracker/1` | Tracker snapshot in a tracker-neutral shape (below). Written by the tracker adapter |
| `health.json` | `alignment.health/1` | Health check history per service (last 20 results) |
| `briefing.json` | `alignment.briefing/1` | Everything the views show, plus an `inputs` fingerprint of what it was built from |
| `BRIEFING.md` | — | Overview, Track and Plan as Markdown |
| `briefing.html` | — | All four views, one self-contained file |

`tracker.json`:

```json
{
  "schema": "alignment.tracker/1",
  "adapter": "jira", "project": "ABC", "base_url": "https://site.atlassian.net",
  "fetched_at": "2026-12-12T10:00:00Z",
  "max_updated": "2026-12-12T09:41:07Z",
  "milestones": [{"id": "10001", "name": "v1.0", "due": "2027-01-31", "released": false, "url": "…"}],
  "items": [{
    "id": "ABC-12", "type": "epic|story|task|spike|bug", "title": "…",
    "status": "todo|doing|done", "status_name": "In Review",
    "parent": "ABC-3", "milestones": ["v1.0"], "labels": [], "rank": 4,
    "blocked": false, "url": "…",
    "created": "…", "updated": "…", "resolved": null,
    "decisions": ["2026-11-02 — Use Postgres. …"], "outcome": null
  }]
}
```

`max_updated` is the latest `updated` time of any item, used to tell whether the
snapshot is behind the tracker. Times are ISO 8601 with an offset.

### Store

```yaml
briefing:
  store: git                       # git | folder | local
  repo: git@github.com:you/briefings.git
  path: my-project                 # folder inside the store; default: repo folder name
  clone: ~/.alignment/stores/briefings   # optional local clone location
```

| Store | Where | Notes |
|---|---|---|
| `git` (recommended) | A private git repo shared by all projects, one folder each | `brief` clones it if needed, pulls, writes, commits and pushes. Private even when the project is public; its history is the project's progress over time |
| `folder` | `dir:` + `path` — any directory, e.g. a synced folder | No history, no conflict handling |
| `local` | `.alignment/state/` in the project | Must be gitignored; exists only on this machine |

Tooling shared by all projects (the tracker adapters, e.g.
`tools/jira_to_tracker.py`, and the Briefing library `tools/briefing.py`) lives
in the store's `tools/` folder, not in each project or in the audit skill. `brief`
and `probe` load `briefing.py` from the store clone; `audit`, `init` and `render`
do not need it. Project folders are written only by `brief`.

`branch` (orphan branch in the project repo) and `s3` (S3-compatible bucket) are
reserved for a later version. `store: TBD` marks the Briefing as an acknowledged gap.

---

## Audit checklist

| # | Item | Pass condition |
|---|---|---|
| 1 | Manifest valid | File exists, required fields present, standard version known |
| 2 | README front door | README links to the Jira project and the diagram folder |
| 3 | Services well-formed | Every entry has `id`, `kind`, `purpose`; ids unique; `tracker.service` resolves |
| 4 | No secrets | No manifest value looks like a key, token or credential |
| 5 | Required diagrams present | Every required diagram has a D2 source with valid metadata and, once current, an up-to-date rendered SVG |
| 6 | Diagram status | No required diagram is `status: tbd` |
| 7 | Diagram currency | No file under `covers` changed after `drawn_at` |
| 8 | Services depicted | Every service appears in at least one diagram's `depicts` |
| 9 | Jira reachable | Project exists and can be queried |
| 10 | Epic template | Every Epic has the required sections |
| 11 | Hierarchy | Every Story, Task, Spike sits under an Epic or Story |
| 12 | Implementation record | Done items have a PR/commit link, implementation note, or Spike outcome |
| 13 | Exemption reasons | Every exemption has a non-empty reason |
| 14 | Project summary | `summary`, `status` and `commands` are present and valid (1.2) |
| 15 | Health declared | Every service has a `health` check, or `none` with a reason (1.2) |
| 16 | Services stable | The latest check of every service passed and is at most 7 days old (1.2) |
| 17 | Milestones | Every Epic not Done has a fix version or the `unscheduled` label (1.2, tracker) |
| 18 | Briefing current | The store is reachable and holds a Briefing built from the current manifest, diagrams, health results and tracker state (1.2) |

Items 14–18 are ⚪ on standard 1.0 and 1.1.

Statuses: ✅ pass · 🟡 TBD (acknowledged gap) · ❌ missing/failing · ➖ exempt ·
⚪ not checked (a dependency failed, or the tracker is unreachable).
