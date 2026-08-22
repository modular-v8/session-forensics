"""Lightweight check for issue #1: `SF_CALL_CAP=0` (or any non-positive value)
must mean uncapped, while the *default* (unset) must stay bounded at 25 --
see config.py's `call_cap()` docstring for why the default can't simply
become unlimited too (spec.md ties it to the provider's daily rate limit).

Not a pytest suite -- matches tests/ci_smoke.py's convention: a single
script, plain asserts, non-zero exit on any failure, standard library only.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from session_forensics import config, worker  # noqa: E402
from session_forensics.digest.model import Digest  # noqa: E402

_failures: list[str] = []


def check(label: str, condition: bool) -> None:
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {label}")
    if not condition:
        _failures.append(label)


def main() -> int:
    # A real GEMINI_API_KEY/OPENROUTER_API_KEY may already be in this
    # environment (config.py's docstring: `setx` is a supported, persistent
    # path). should_call_provider() checks key presence before the cap, so
    # without a guaranteed key these checks would silently test "no_key"
    # instead of the cap logic. A fake key isolates the cap in isolation.
    _with_env({"SF_CALL_CAP": None, "GEMINI_API_KEY": "test-key"}, _check_default_still_caps_at_25)
    _with_env({"SF_CALL_CAP": "0", "GEMINI_API_KEY": "test-key"}, _check_zero_is_unlimited)
    _with_env({"SF_CALL_CAP": "-1", "GEMINI_API_KEY": "test-key"}, _check_negative_is_unlimited)
    _with_env({"SF_CALL_CAP": "3", "GEMINI_API_KEY": "test-key"}, _check_positive_cap_still_enforced)

    if _failures:
        print(f"\n{len(_failures)} FAILURE(S):")
        for f in _failures:
            print(f"  - {f}")
        return 1
    print("\nALL CHECKS PASSED")
    return 0


def _with_env(overrides: dict[str, str | None], fn) -> None:
    saved = {key: os.environ.get(key) for key in overrides}
    try:
        for key, value in overrides.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        fn()
    finally:
        for key, old in saved.items():
            if old is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = old


def _digest_with_calls(n: int) -> Digest:
    digest = Digest(session_id="cap-test")
    digest.calls = n
    return digest


def _check_default_still_caps_at_25() -> None:
    print("\n=== SF_CALL_CAP unset: default cap (25) still enforced ===")
    check("call_cap() defaults to 25", config.call_cap() == 25)
    can_call, reason = worker.should_call_provider(_digest_with_calls(25))
    check("cap_reached once calls hits the default", (can_call, reason) == (False, "cap_reached"))


def _check_zero_is_unlimited() -> None:
    print("\n=== SF_CALL_CAP=0: uncapped ===")
    can_call, reason = worker.should_call_provider(_digest_with_calls(10_000))
    check("SF_CALL_CAP=0 never reports cap_reached, even at 10,000 calls", (can_call, reason) == (True, None))


def _check_negative_is_unlimited() -> None:
    print("\n=== SF_CALL_CAP=-1: also treated as uncapped ===")
    can_call, reason = worker.should_call_provider(_digest_with_calls(10_000))
    check("a negative cap never reports cap_reached", (can_call, reason) == (True, None))


def _check_positive_cap_still_enforced() -> None:
    print("\n=== SF_CALL_CAP=3: an explicit positive cap is still honoured ===")
    below = worker.should_call_provider(_digest_with_calls(2))
    at = worker.should_call_provider(_digest_with_calls(3))
    check("below the cap: allowed", below == (True, None))
    check("at the cap: cap_reached", at == (False, "cap_reached"))


if __name__ == "__main__":
    raise SystemExit(main())
