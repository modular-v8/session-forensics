"""Lightweight check for issue #2: the digest's *filename* should identify
the session by its title, not just its opaque session id, and a rename
(no title -> titled, or title changed later) must not leave a stale
duplicate file behind.

Not a pytest suite -- matches tests/ci_smoke.py's convention: a single
script, plain asserts, non-zero exit on any failure, standard library only.
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from session_forensics import worker  # noqa: E402
from session_forensics.digest.model import Digest  # noqa: E402
from session_forensics.output import locate  # noqa: E402

_failures: list[str] = []


def check(label: str, condition: bool) -> None:
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {label}")
    if not condition:
        _failures.append(label)


def main() -> int:
    _check_filename_helper()
    _check_write_then_rename_on_title_change()

    if _failures:
        print(f"\n{len(_failures)} FAILURE(S):")
        for f in _failures:
            print(f"  - {f}")
        return 1
    print("\nALL CHECKS PASSED")
    return 0


def _check_filename_helper() -> None:
    print("\n=== locate.digest_filename() ===")
    check("no title yet: plain session-id filename",
          locate.digest_filename("abc-123", None) == "abc-123.md")
    check("titled: slug leads, full session id still trails the filename",
          locate.digest_filename("abc-123", "Fix the login bug") == "fix-the-login-bug--abc-123.md")
    check("punctuation-only title has nothing to slugify: falls back to plain session id",
          locate.digest_filename("abc-123", "!!!") == "abc-123.md")
    long_title = "a" * 200
    long_name = locate.digest_filename("abc-123", long_title)
    check("an overlong title is clipped, not left to blow past filesystem limits",
          len(long_name) < len(long_title))
    check("the full session id always survives clipping, since it's the unique part",
          long_name.endswith("--abc-123.md"))


def _check_write_then_rename_on_title_change() -> None:
    print("\n=== worker._write_digest(): renaming drops the old file, keeps only the new one ===")
    tmp = Path(tempfile.mkdtemp(prefix="sf_filename_test_"))
    try:
        digest = Digest(session_id="rename-test")

        worker._write_digest(tmp, digest)
        first = tmp / "rename-test.md"
        check("no title yet: written under the plain session-id name", first.is_file())

        digest.ai_title = "Investigate the flaky test"
        worker._write_digest(tmp, digest)
        second = tmp / "investigate-the-flaky-test--rename-test.md"
        check("title assigned: written under the new, titled name", second.is_file())
        check("the old untitled file was cleaned up, not left behind", not first.is_file())

        digest.custom_title = "Renamed by the user"
        worker._write_digest(tmp, digest)
        third = tmp / "renamed-by-the-user--rename-test.md"
        check("custom_title wins over ai_title and produces a further rename", third.is_file())
        check("the previous titled file was cleaned up too", not second.is_file())

        remaining = sorted(p.name for p in tmp.glob("*.md"))
        check("exactly one digest file remains for this session", remaining == [third.name])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
