"""Exercise draft rollover using a real Git repository and a fake provider."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from session_forensics import commit_message


class CommitDraftTest(unittest.TestCase):
    def test_commit_clears_old_draft_and_limits_refresh_to_pending_work(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)

            def git(*args: str) -> str:
                return subprocess.check_output(
                    ["git", "-C", temp, "-c", "user.name=Test",
                     "-c", "user.email=test@example.invalid", *args],
                    stderr=subprocess.PIPE, text=True,
                ).strip()

            git("init", "-q")
            payload = {"cwd": temp, "session_id": "test-session"}
            commit_message.hook_output(payload | {"hook_event_name": "SessionStart"})
            draft = commit_message.draft_path(root, "test-session")
            first = root / "first.txt"
            remaining = root / "remaining.txt"
            first.write_text("First change\n", encoding="utf-8")
            remaining.write_text("Other pending change\n", encoding="utf-8")

            def stop(summary: str) -> str:
                return commit_message.hook_output(payload | {
                    "hook_event_name": "Stop", "last_assistant_message": summary,
                })["systemMessage"]

            response = json.dumps({
                "subject": "Add both changes",
                "body": "Introduce both changes for this test.",
            })
            with patch.object(commit_message, "summarise", return_value=response) as model:
                self.assertIn("Add both changes", stop("Add both changes"))
                self.assertIn("Add both changes", stop("A question about the draft"))
                self.assertEqual(model.call_count, 1)
                self.assertTrue(draft.is_file())

                git("add", "--", first.name)
                git("commit", "-qm", "Add the first change")
                latest = git("rev-parse", "HEAD")[:12]
                model.return_value = json.dumps({
                    "subject": "Add the remaining change",
                    "body": "Keep the second change available for its own commit.",
                })
                notice = stop("Committed the first change, with one file still pending")
                self.assertIn(f"Commit draft since {latest}", notice)
                self.assertIn("Add the remaining change", notice)
                self.assertNotIn("Add both changes", notice)
                prompt = model.call_args.args[0]
                evidence = json.loads(prompt.splitlines()[-1])
                self.assertEqual(evidence["previous_draft"], "")
                self.assertEqual(evidence["latest_codex_summary"], "")
                self.assertEqual(evidence["git_status"], ["?? remaining.txt"])

                git("add", "--", remaining.name)
                git("commit", "-q", "-F", str(draft))
                latest = git("rev-parse", "HEAD")[:12]
                self.assertEqual(stop("Committed the remaining change"),
                                 f"No pending Git changes since {latest}.")
                self.assertFalse(draft.exists())
                self.assertEqual(model.call_count, 2)


if __name__ == "__main__":
    unittest.main()
