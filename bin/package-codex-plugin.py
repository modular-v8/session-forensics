"""Create a local Codex marketplace containing only the plugin runtime."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from shutil import copyfile


RUNTIME = (
    ".codex-plugin/plugin.json",
    "hooks/codex-hooks.json",
    "hooks/run_commit_message.py",
    "src/session_forensics/__init__.py",
    "src/session_forensics/commit_message.py",
    "src/session_forensics/config.py",
    "src/session_forensics/optout.py",
    "src/session_forensics/redact.py",
    "src/session_forensics/repo.py",
    "src/session_forensics/output/__init__.py",
    "src/session_forensics/output/lock.py",
    "src/session_forensics/output/writer.py",
    "src/session_forensics/providers/__init__.py",
    "src/session_forensics/providers/base.py",
    "src/session_forensics/providers/gemini.py",
    "src/session_forensics/providers/openrouter.py",
    "LICENSE",
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="New directory for the marketplace")
    args = parser.parse_args()
    source = Path(__file__).resolve().parents[1]
    destination = args.destination.resolve()
    destination.mkdir(parents=True)
    manifest = json.loads((source / ".codex-plugin/plugin.json").read_text(encoding="utf-8"))
    name = manifest["name"]
    for relative in RUNTIME:
        target = destination / "plugins" / name / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        copyfile(source / relative, target)
    marketplace = destination / ".agents/plugins/marketplace.json"
    marketplace.parent.mkdir(parents=True)
    marketplace.write_text(json.dumps({
        "name": "session-forensics-local",
        "interface": {"displayName": "Session Forensics"},
        "plugins": [{"name": name, "source": {
            "source": "local",
            "path": f"./plugins/{name}",
        }}],
    }, indent=2) + "\n", encoding="utf-8")
    print(destination)


if __name__ == "__main__":
    main()
