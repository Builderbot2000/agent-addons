#!/usr/bin/env python3
"""Fail if a plugin's name or description differs between its manifests and the marketplace."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFESTS = ("plugin.json", ".claude-plugin/plugin.json")


def main():
    errors = []
    market = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
    listed = set()

    for entry in market["plugins"]:
        folder = (ROOT / entry["source"]).resolve()
        listed.add(folder)
        for manifest in MANIFESTS:
            path = folder / manifest
            if not path.is_file():
                errors.append(f"{entry['name']}: missing {manifest}")
                continue
            data = json.loads(path.read_text(encoding="utf-8"))
            for key in ("name", "description"):
                if data.get(key) != entry.get(key):
                    errors.append(f"{entry['name']}: {key} in {manifest} differs from marketplace.json")
            if "version" in data:
                errors.append(f"{entry['name']}: remove version from {manifest} (see README)")

    for folder in sorted((ROOT / "plugins").iterdir()):
        if folder.is_dir() and folder.resolve() not in listed:
            errors.append(f"{folder.name}: not listed in marketplace.json")

    print("\n".join(errors) if errors else "Manifests match.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
