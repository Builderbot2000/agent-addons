# agent-addons

A collection of add-ons that extend what Claude can do. Each add-on is self-contained and can be installed on its own.

## Layout

Each kind of add-on gets its own folder, and each add-on is a subfolder inside it. For example, a skill lives in `skills/<name>/`, and its instructions are in that folder's `SKILL.md`.

## Installing a skill

- **Claude app:** zip the skill's folder and add it as a skill.
- **Claude Code:** copy the skill's folder into `~/.claude/skills/` to use it in all your projects, or into `.claude/skills/` inside a project to use it there only.

Some skills need tools or connectors of their own. If so, the skill's `SKILL.md` lists them.
