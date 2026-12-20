# Jira templates — v1.0

## Epic description

```
## Problem
What is wrong or missing, and for whom.

## Outcome
What is true when this Epic is done. Observable, not a task list.

## Non-goals
What this Epic deliberately does not cover.

## Acceptance criteria
- [ ] ...

## Decisions
- YYYY-MM-DD — Decision. Why. (Link the Spike if one produced it.)
```

The audit matches the five headings by name (case-insensitive; any heading level
or bold line works). Empty sections still count as present; write `TBD` in a
section that is not decided yet.

## Story description

```
As a <who>, I want <what>, so that <why>.   (or a plain description)

Acceptance criteria
- [ ] ...
```

## Task description

Free text: what needs doing and why. Bugs follow the same rule.

## Spike

Description: the question and the time box. When Done, add a comment:

```
Outcome: <finding or decision>. <Link to the Epic's Decisions entry if one was made.>
```

## Implementation note (Done Story/Task with no linked PR or commit)

```
Implementation note: what was built, where it lives, and any deviation from the plan.
```

## Milestones (standard 1.2)

Milestones are Jira **fix versions** (Project settings → Releases). Give each a
release date so the roadmap can order it. Put every Epic that is not Done in a
fix version, or label it `unscheduled` if it has no milestone yet. Stories and
Tasks inherit their Epic's milestone unless they set their own.
