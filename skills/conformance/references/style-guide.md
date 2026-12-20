# Diagram Style Guide — v1.1

One visual language across every project. Diagrams are written in D2, drawn
from the code, for human understanding first. D2 does the layout; you choose
what goes in, how it is grouped, and the direction it reads.

(Standard 1.0 projects still use hand-drawn SVG; the colours and roles below are
the same, applied by hand.)

## Files

- `<id>.d2` is the source. `<id>.svg` is rendered from it and committed.
- Every diagram starts with its metadata line, then imports the shared styles:

```d2
# alignment: {"id":"containers","status":"current","drawn_at":"3f2a9c1","covers":["src/**"],"depicts":["github","main-db"]}
...@_style
direction: right
```

- `_style.d2` in the diagrams folder holds the classes below. `init` writes it.
  Change colours there, never per diagram.
- Render: `alignment.py render <repo>`, which runs
  `d2 --layout elk --pad 40 --theme 0 <id>.d2 <id>.svg` for every diagram.
  ELK gives orthogonal, right-angled edges. Do not use the TALA engine (paid).

## Title

Every diagram has a title in the top-left: diagram name and project, then
`drawn at <short sha> · <date>`. Use one text object with the `title` class
(a markdown block gets clipped, and two objects at `top-left` overlap):

```d2
title: "Containers — mechanical-muse\ndrawn at 3f2a9c1 · 2026-12-12" {class: title}
```

`_style.d2` also sets the `#FAFAF7` background.

## Roles (classes in `_style.d2`)

| Role | Class | Shape | Fill | Stroke |
|---|---|---|---|---|
| The system itself / our code | `system` | rectangle, radius 10 | `#E8F0FE` | `#2F6FEB` |
| Our data stores | `store` | cylinder | `#E6F4EA` | `#1A7F37` |
| Persisted entity (data-model) | `entity` | table, green header, white rows | `#E6F4EA` | — |
| External service (from `services`) | `external` | rectangle, radius 10, dashed | `#FFFFFF` | `#8C959F` |
| People / actors | `actor` | person | `#FFF4E5` | `#BC4C00` |
| Boundary (system, env, region) | `boundary` | container, radius 14, dashed, label top-left | transparent | `#D0D7DE` |
| Async / queue | `queue` | queue | `#F3E8FF` | `#8250DF` |
| Needs attention (use sparingly) | `attention` | adds a red stroke | — | `#CF222E` |
| Title (top-left) | `title` | text, 18px bold | — | — |
| Sequence container | `sequence` | sequence diagram, no fill or border | — | — |

Every node gets exactly one role class: `api: API server {class: system}`.
Add `attention` alongside another role: `{class: [system; attention]}`.

## Edges

| Meaning | Class | Line |
|---|---|---|
| Synchronous call | `sync` | solid |
| Async / event | `async` | dashed |
| Deploys to / runs on | `runs-on` | dotted |

- The arrow points the way data or control flows.
- Every edge has a short verb label: `api -> db: reads/writes {class: sync}`.

## Composition

- Reading order: actors → our system → external services. Use `direction: right`
  for small diagrams; switch to `direction: down` when the result is wider than
  it is tall, or it renders too small to read at a glance.
- Data-model entities use the `entity` class (a D2 `sql_table`): one row per
  field, `name: description`. Don't give a table the `store` class: D2 uses a
  table's stroke as its row colour.
- Group related nodes in `boundary` containers. Keep to about 12 nodes per
  diagram; split it if there are more.
- Node labels: sentence case, a name plus at most one detail line
  (`"Engine\nNode + TypeScript"`).
- Every service listed in `depicts` must be drawn and labelled with its `id` or
  provider name.
- Sequence diagrams: put the steps in a container with the `sequence` class
  and an empty label (`seq: "" {class: sequence}`), so the title stays outside
  it. Declare actors in reading order, give every message a `sync` or `async`
  class, and number the steps (`user -> api: 1. continue {class: sync}`).
  Don't name the container `steps`, `layers` or `scenarios`: D2 reserves them.
- State diagrams: states as `system` nodes; start is a small filled circle
  (`start: "" {shape: circle; width: 16; style.fill: "#1F2328"}`), end the same
  with a double border (`style.double-border: true`).

## Checking your drawing

After rendering, open the SVG in a browser, screenshot it, and fix: overlapping
labels, edges crossing nodes, cramped areas, unclear grouping, unreadable
contrast. Fix it in the `.d2` (regroup, change `direction`, split the diagram),
re-render, and check again. Do this before setting `status: current`.
