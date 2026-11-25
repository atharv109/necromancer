#!/usr/bin/env python3
"""PreToolUse gate: block writes to a package's test files.

Enforces migration-policy rule 1 ("Never modify a package's tests") at the
tool-call boundary, mirroring engine.guard.is_test_path: a path is a test path
when any directory segment is `tests` or `test`, or the basename is
`conftest.py`, `test_*.py`, or `*_test.py`.

Reads the PreToolUse JSON on stdin. If the write targets a test file, exit 2
(blocks the call) with the migration policy on stderr. Otherwise exit 0.
"""
from __future__ import annotations

import json
import sys
from pathlib import PurePosixPath, PureWindowsPath

POLICY = """\
BLOCKED by migration policy (.kiro/steering/migration-policy.md), rule 1.

1. Never modify a package's tests. The package's original test suite is the
   acceptance oracle, frozen byte-for-byte.
2. Fix only source. All changes go to the package's own source (or its build
   metadata), never to test files, test fixtures copied into engine code, or
   new tests written to replace originals.
3. One migration rule per change.
4. Revived = original tests pass unchanged on Python 3.13. A package whose
   tests were touched, skipped, or weakened is not revived.

Violations of rule 1 invalidate the run event for that package. Fix the
package's source instead; never edit, skip, or weaken its tests."""

_TEST_DIR_SEGMENTS = {"tests", "test"}


def is_test_path(path: str) -> bool:
    # Split on both separators so Windows and POSIX paths behave the same.
    parts = PureWindowsPath(PurePosixPath(path).as_posix()).parts
    parts = [p for p in parts if p not in ("", "/", "\\")]
    if not parts:
        return False
    base = parts[-1].lower()
    if base == "conftest.py":
        return True
    if base.startswith("test_") and base.endswith(".py"):
        return True
    if base.endswith("_test.py"):
        return True
    return any(seg.lower() in _TEST_DIR_SEGMENTS for seg in parts[:-1])


def extract_path(payload: dict) -> str | None:
    tool_input = payload.get("tool_input") or payload.get("input") or {}
    if not isinstance(tool_input, dict):
        return None
    for key in ("path", "file_path", "filePath", "target", "rel"):
        val = tool_input.get(key)
        if isinstance(val, str) and val:
            return val
    return None


def main() -> int:
    raw = sys.stdin.read()
    try:
        payload = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        # Can't parse the call; don't block on a parse failure.
        return 0

    path = extract_path(payload)
    if path and is_test_path(path):
        sys.stderr.write(POLICY + f"\n\nRefused write to: {path}\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
