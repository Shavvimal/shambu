#!/usr/bin/env python3
"""Write the manifest that Codex reads from the portable manifest.

`plugin.json` at the repository root is the source for Codex and Antigravity. Codex CLI reads
`.codex-plugin/plugin.json`, so this script writes that file as a projection of the root one: the same
name, version and description, the skills folder, and the settings under `extensions["com.openai"]`.
Never edit the projection by hand.

    python3 scripts/sync_plugin_manifest.py           write .codex-plugin/plugin.json
    python3 scripts/sync_plugin_manifest.py --check   write nothing; exit 1 when the file is missing or stale

`tests/test_plugin_manifest.py` compares the same text and runs `--check`, so `make check` fails on a stale projection.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "plugin.json"
PROJECTION = ROOT / ".codex-plugin" / "plugin.json"


def projection(manifest: dict) -> dict:
    """The Codex manifest for one portable manifest."""
    compat = {key: manifest[key] for key in ("name", "version", "description")}
    compat["skills"] = "./skills/"
    compat.update(manifest["extensions"]["com.openai"])
    return compat


def main(argv: list[str]) -> int:
    wanted = json.dumps(projection(json.loads(SOURCE.read_text(encoding="utf-8"))), indent=2) + "\n"
    current = PROJECTION.read_text(encoding="utf-8") if PROJECTION.is_file() else None
    if current == wanted:
        return 0
    if "--check" in argv:
        state = "missing" if current is None else "stale"
        sys.stderr.write(f".codex-plugin/plugin.json is {state}. Run: python3 scripts/sync_plugin_manifest.py\n")
        return 1
    PROJECTION.parent.mkdir(parents=True, exist_ok=True)
    PROJECTION.write_text(wanted, encoding="utf-8")
    sys.stdout.write("wrote .codex-plugin/plugin.json\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
