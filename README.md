# agent-addons

A collection of add-ons that extend what your AI agent can do. The skills are plain `SKILL.md` files, so they aren't tied to one agent. The repo is a plugin marketplace: you add it once, then install any of its plugins and receive updates when they change.

## Installing

**Claude desktop or claude.ai:** go to the Plugins page, choose **Add**, then **Add marketplace**, and enter `Builderbot2000/agent-addons`. Then install the plugins you want from it.

**Claude Code:**

```
/plugin marketplace add Builderbot2000/agent-addons
/plugin install <plugin>@builderbot-agent-addons
```

To get changes automatically, turn on auto-update for this marketplace under **Marketplaces** in `/plugin`. Otherwise, run `/plugin marketplace update builderbot-agent-addons`.

**Codex:**

```
codex plugin marketplace add Builderbot2000/agent-addons
codex plugin add <plugin>@builderbot-agent-addons
```

**Copilot CLI:**

```
copilot plugin marketplace add Builderbot2000/agent-addons
copilot plugin install <plugin>@builderbot-agent-addons
```

**Antigravity CLI** installs each plugin from its own link:

```
agy plugin install https://github.com/Builderbot2000/agent-addons/tree/main/plugins/<plugin>
```

**Gemini CLI** installs one skill at a time. Google now limits it to paid API keys and enterprise licenses, so most Gemini users need Antigravity instead:

```
gemini skills install https://github.com/Builderbot2000/agent-addons --path plugins/<plugin>/skills/<skill>
```

**Cursor, OpenCode and others:** the third-party [`skills`](https://github.com/vercel-labs/skills) tool copies the skills to where your agent looks for them:

```
npx skills add Builderbot2000/agent-addons
```

## Layout

- `.claude-plugin/marketplace.json` lists every plugin in the repo.
- Each plugin lives in `plugins/<name>/`, with its skills in `skills/<skill>/SKILL.md`.
- Each plugin has two manifests: `plugin.json` in the open Agent Plugins format, and `.claude-plugin/plugin.json` for Claude.

To add a plugin, create its folder under `plugins/` and add an entry for it in `marketplace.json`. The name and description must match in all three files. Run `python3 scripts/check_manifests.py` to check; CI runs it too. Leave `version` out of the manifests: in Claude Code, setting it holds users on that version until it changes.

Some plugins need tools or connectors of their own. If so, their skills list them.
