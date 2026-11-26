"""Launch the Codex hook from its installed plugin directory."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from session_forensics.commit_message import main

if __name__ == "__main__":
    raise SystemExit(main())
