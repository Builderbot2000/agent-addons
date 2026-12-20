# agent-addons

A collection of add-ons that extend what Claude can do. The repo is a plugin marketplace: you add it once, then install any of its plugins and receive updates when they change.

## Installing

**Claude desktop or claude.ai:** go to the Plugins page, choose **Add**, then **Add marketplace**, and enter `Builderbot2000/agent-addons`. Then install the plugins you want from it.

**Claude Code:**

```
/plugin marketplace add Builderbot2000/agent-addons
/plugin install <plugin>@builderbot-agent-addons
```

To get changes automatically, turn on auto-update for this marketplace under **Marketplaces** in `/plugin`. Otherwise, run `/plugin marketplace update builderbot-agent-addons`.

## Layout

- `.claude-plugin/marketplace.json` lists every plugin in the repo.
- Each plugin lives in `plugins/<name>/`, with its own `.claude-plugin/plugin.json`, and its skills in `skills/<skill>/SKILL.md`.

To add a plugin, create its folder under `plugins/` and add an entry for it in `marketplace.json`.

Some plugins need tools or connectors of their own. If so, their skills list them.
