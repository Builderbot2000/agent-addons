---
name: conformance
description: Audit a project's conformance to the Project Alignment Standard (manifest with full vendor/service profile and health checks, README front door, required D2 diagram library with rendered SVGs, Jira specs as Epics/Stories/Tasks/Spikes with implementation records and milestones, and a generated Briefing), reporting each item as pass, TBD, missing, exempt or not checked; build the project Briefing (Overview, Model, Track, Plan) with `brief`; or scaffold a project with `init`. Use when the user asks to audit, check conformance or alignment, run the standard, set up or init a project, build or refresh the briefing, asks where a project stands, what is next, what was decided, whether its services are up, or what is TBD. Not a code-quality review.
---

# Project Alignment Standard

The standard itself is in `references/standard.md` — read it before answering
questions about what the standard requires. Diagram drawing rules are in
`references/style-guide.md`; Jira templates in `references/jira-templates.md`.

This skill is an **audit**: it checks whether the project has what the standard
requires, in the required form. Never review or judge the code itself, never
infer services or traits from the code while auditing (the audit reports what
the manifest says), and never change the project while auditing. `init` is the
exception: it drafts values from the repo for the user to confirm (see below).

Script: `scripts/alignment.py` (Python 3 + PyYAML; `render` also needs the `d2` CLI). Below, `$SKILL` is this
skill's folder. `brief` and `probe` also need the Briefing library, `tools/briefing.py` in the
Briefing store (fetched by `store`; needs access to the store repo); `audit`, `init` and `render` do
not, and without it audit items 16 and 18 come back not checked.

**Where steps run.** `render` needs the `d2` CLI and `probe` needs open
network access to every service's health URL. A cloud session usually has
neither (no d2, and a proxy that blocks most hosts). In a cloud session, run
`render` and `probe` (and `brief` without `--no-probe`) on the user's own
computer through Remote Control, in their local clone of the repo; run the
rest (audit, init, the Jira steps) wherever you are. A probe the local network
refuses is reported as `blocked` ("not checked") and never written to the
health history, so a sandbox can't publish false outages.

## Mode: audit (default)

1. **Repo-side checks** (items 1–8, 13–16, 18):

   ```
   python "$SKILL/scripts/alignment.py" audit <repo> --json
   ```

   Use the results as they are. Items 9–12 and 17 come back `pending` (or
   exempt / not-checked) with the tracker details in `tracker`. Items 14–18 are
   ⚪ on standard 1.0/1.1 — mention that moving to 1.2 enables them.

2. **Tracker checks** (items 9–12, 17), only for items still `pending`. With
   `tracker.adapter: jira`, use the Atlassian connector, read-only:

   - Get the cloudId via `getAccessibleAtlassianResources` matching the site of
     the tracker service entry (`links.console` host), if one is recorded.
   - **9 Jira reachable** — `searchJiraIssuesUsingJql` with `project = KEY`
     (maxResults 1). Project missing → ❌. Connector not connected, not
     authorized, or erroring → ⚪ for 9–12, and tell the user to authorize the
     Atlassian connector with `/mcp`. If 9 fails, 10–12 are ⚪.
   - **10 Epic template** — `project = KEY AND issuetype = Epic`, fetch
     descriptions. Each Epic must contain headings Problem, Outcome, Non-goals,
     Acceptance criteria, Decisions (case-insensitive, any heading level or bold
     line). Missing a heading → ❌ listing the Epic and missing sections. All
     sections present but some are only `TBD` → 🟡. No Epics at all → 🟡
     ("no specs recorded yet").
   - **11 Hierarchy** — `project = KEY AND issuetype not in (Epic, Sub-task, Subtask) AND parent is EMPTY`.
     Any result → ❌ listing keys. (Spikes may be a Spike issue type or a Task
     labelled `spike`.)
   - **12 Implementation record** — `project = KEY AND statusCategory = Done AND issuetype != Epic`.
     For each: Spike (issue type or label) needs a comment starting `Outcome:`;
     other items need a remote link / development link to a PR or commit, or a
     comment starting `Implementation note:`. Missing → ❌ listing keys. For more
     than 50 Done items, check the 50 most recently resolved and say so.
   - **17 Milestones** — `project = KEY AND issuetype = Epic AND statusCategory != Done AND fixVersion is EMPTY AND (labels is EMPTY OR labels not in (unscheduled))`.
     Any result → ❌ listing keys ("assign a fix version or label `unscheduled`").
   - **18 tracker freshness** — only if item 18 is ✅ and `briefing.needs_tracker_check`:
     `project = KEY ORDER BY updated DESC` (maxResults 1). If that issue's
     `updated` is later than `briefing.tracker_max_updated` (compare as times
     with offsets), set 18 to ❌ "tracker changed since the Briefing was built —
     rebuild with brief".

   Never create, edit, transition or comment on Jira issues during an audit.

3. **Report** in this shape:

   ```
   Alignment audit — <project>  (standard 1.0, profile <p>)
   Summary: ✅ n · 🟡 n · ❌ n · ➖ n · ⚪ n

   | # | Item | Status | Details |
   ...
   ```

   Then two short lists: **TBD** (acknowledged gaps) and **Missing / failing**,
   each with the concrete fix (e.g. "draw `containers` — run the draw step",
   "add `Implementation note:` to ABC-41"). Never print a value item 4 flagged
   as a secret; name its path only.

   Offer to write the report to `docs/CONFORMANCE.md`; only write it if the user
   says yes.

## Mode: brief

Builds the Briefing: four views (Overview, Model, Track, Plan) compressed from
the manifest, the diagrams, health checks and the tracker, written as plain
JSON + Markdown + one HTML file to the store in `briefing` (section H of the
standard). Standard 1.2 only. Use it when the user asks to build or refresh the
briefing, or after an audit reports item 18 stale.

1. **Tracker snapshot.** With `tracker.adapter: jira`, read-only through the
   Atlassian connector (cloudId as in the audit). Shared tooling (the tracker
   adapters and `briefing.py`, which `brief` loads) lives in the store repo, not
   in this skill: run
   `python "$SKILL/scripts/alignment.py" store <repo>` to clone or update the
   store and get its `tools` folder. Run it **first**, before any Jira calls:
   if it fails, stop and tell the user exactly what to add (for a cloud
   session: add the store repo, e.g. `holonarchic/projects`, to the project's
   repositories in Project settings; on a laptop: GitHub access to that repo).

   - One search: `project = KEY ORDER BY Rank ASC`, view `full`, maxResults 100,
     fields `summary, issuetype, status, parent, fixVersions, labels, created,
     updated, resolutiondate, issuelinks, flagged, description, comment`.
     The result is usually large enough to be saved to a file by the harness;
     use that file. If it comes back inline, save it verbatim to the
     scratchpad. More than 100 issues: page with `nextPageToken` and pass every
     page file, first page first.
   - `getJiraProjectVersions` (via `executeRead`) with `projectIdOrKey: KEY`;
     save its result verbatim.
   - Convert:

     ```
     python -I "<tools>/jira_to_tracker.py" --project KEY --site <site> \
       --issues <search file>... --versions <versions file> -o <scratchpad>/tracker.json
     ```

     It maps types and statuses, takes rank from the result order, reads an
     Epic's Decisions bullets (TBD skipped) and a Spike's `Outcome:` comment,
     marks items blocked by an open "is blocked by" link or the flag, and keeps
     nothing else from descriptions or comments. If the tool is missing from
     the store (an older store), say so and stop rather than building the
     snapshot by hand.

   If the connector is unavailable, build without `--tracker` (it reuses the
   stored snapshot, if any) and say the Track and Plan views are not current.

2. **Build:**

   ```
   python "$SKILL/scripts/alignment.py" brief <repo> --tracker <scratchpad>/tracker.json
   ```

   It runs the health checks first (`--no-probe` to skip), renders
   `briefing.json`, `BRIEFING.md` and `briefing.html` into the store, and for a
   `git` store commits and pushes to the user's state repo (`--no-push` to keep
   it local). Health checks alone: `alignment.py probe <repo>`.

   Between skill runs, the store's scheduled `health` workflow
   (`.github/workflows/health.yml`, daily) re-probes each project from
   the store alone and updates its health and Briefing when a state changes.
   It needs the probe targets that `probe`/`brief` record in `health.json` and
   the SVG copies that `brief` saves in `<project>/diagrams/`, so a project
   joins the schedule after its first `brief` with this version.

3. **Show it.** Give a short summary (status, services not stable, in progress,
   next up, open threads). Opening `briefing.html` in a browser is optional:
   do it only if the user asks and a browser is available.

**Default store.** Projects share one collective store:
`https://github.com/holonarchic/projects.git` (`DEFAULT_BRIEFING_REPO` in the
script), one folder per project named after the repo. `init` writes it into
the manifest; use another private repo only if the user names one, and never
create one. Never put secrets in the Briefing; services show
only their `secret_ref`.

## Mode: init

Scaffolds a project so it starts at 🟡 instead of ❌. Don't open with a list of
questions. Draft the values yourself first, then show them for the user to
correct:

- **Profile, traits, critical flows** — infer from the README, CLAUDE.md, docs and
  code layout (e.g. a `python -m pkg.*` tool with no server → `cli`; a database
  or SQLite file → `persistent-data`; a status/stage column with transitions →
  `entity-lifecycle`, named after that entity). Flows: the 1–3 paths the docs
  call the main ones.
- **Jira site and project** — with the Atlassian connector,
  `getAccessibleAtlassianResources` for the site, then `listJiraProjects`; pick
  a project only if its key or name clearly matches the repo, otherwise use
  `TBD`. Without the connector, `TBD`.
- **summary, commands, services** — draft from the README/docs, the commands
  the docs tell people to run, and the external hosts and tools the code calls.
  Give each service a `health` check (a public endpoint or status page, or
  `none` with a reason). Never put a secret value in the manifest.

Show the drafted values in one short list, each with its evidence (file or
fact), mark anything uncertain, and run init with them right away rather than
waiting; the user corrects the manifest afterwards. Ask only for what can't be
found. The Briefing store defaults to the collective store (see Mode: brief).
Then:

```
python "$SKILL/scripts/alignment.py" init <repo> --profile P --project KEY [--site HOST] [--traits a,b] [--flows x,y]
```

It writes `.alignment.yml` (standard 1.2, with TBD placeholders), the shared
`_style.d2`, and a TBD placeholder `.d2` per required diagram, and never
overwrites existing files. Afterwards:

- Write the drafted `summary`, `status`, `commands` and `services` into the
  manifest, with a comment on each inferred value. Ask the user to add any
  dependency the code doesn't show.
- Check the Briefing store right away with `alignment.py store <repo>`; if it
  is unreachable, tell the user what to add (see Mode: brief) and carry on.
- If the project has no Jira project yet and the user wants one, create it as
  described in **Creating the Jira project** below, then put its key in the
  manifest and README.
- Add a README front-door section (Jira project link, or the key/`TBD`, plus a
  link to the diagram folder) on a branch, and say you did.
- Run the audit and show the result.

### Creating the Jira project

The Atlassian connector cannot create a Jira project (no such operation;
don't spend calls on `discover`). Create it through Jira's REST API from the
user's own signed-in browser session:

1. Open `https://<site>/jira/projects` in a browser the user is signed in to
   (Claude's built-in browser or Claude in Chrome). If it isn't signed in, ask
   the user to sign in there; never type their password.
2. With the page's JavaScript tool, same origin, headers
   `Content-Type: application/json` and `X-Atlassian-Token: no-check`:
   - `GET /rest/api/3/myself` for the lead's `accountId`;
   - `POST /rest/api/3/project` with `{key, name, projectTypeKey: "software",
     projectTemplateKey: "com.pyxis.greenhopper.jira:gh-simplified-agility-kanban",
     leadAccountId, assigneeType: "UNASSIGNED", description}` (team-managed
     Kanban). 201 returns the new key.
3. Confirm with the connector (`searchJiraIssuesUsingJql` `project = KEY`).

Creating the project is the only write during init. Milestones (fix
versions), Epics and backfilled items are created the same way only when the
user asks for a backfill: `POST /rest/api/2/version`, `POST /rest/api/2/issue`
(wiki-markup `h2.` headings for the Epic template), `POST
/rest/api/2/issue/{key}/comment`, and `/transitions` for status.

## Finishing: sync local with remote (optional)

At the end of an init, a backfill or diagram work, offer to bring the user's
local copies in line with GitHub, on their computer through Remote Control:
in the project's local clone, `git fetch`, then fast-forward the branches
that were changed remotely (`git pull --ff-only` on the default branch, and
the work branch if it still exists); in the store clone (`alignment.py store
<repo>` prints its path), `git pull --ff-only`. Report anything that can't
fast-forward (local commits, uncommitted changes) instead of merging or
discarding it, and push nothing without the user's OK.

## Fixing diagrams (separate from the audit)

When the user asks to draw or redraw a diagram: read the relevant code, follow
`references/style-guide.md`, and write `<path>/<id>.d2` with the metadata line
(`status: current`, `drawn_at` = `git rev-parse HEAD`, `covers`, `depicts`).
Render it:

```
python "$SKILL/scripts/alignment.py" render <repo> [<id> ...]
```

`render` needs the `d2` CLI (run it on the user's computer in a cloud
session; see **Where steps run**). Look at the SVG (open it in a browser and
screenshot it, or render it to an image), fix layout problems in the `.d2`,
re-render, then re-run the audit. Never edit a rendered SVG by hand.

## Migrating to 1.2

Set `standard: "1.2"`, add `summary`, `status`, `commands`, `briefing`, and a
`health` entry per service (ask the user for the values), then run `brief` and
the audit.

Projects on `standard: "1.0"` keep hand-drawn SVGs (metadata in
`<metadata id="alignment">`). To migrate one, write a `.d2` for each diagram
from the code (do not trace the old SVG), render them all, set
`standard: "1.1"`, and re-run the audit.
