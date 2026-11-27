#!/usr/bin/env python3
"""PreToolUse gate: block writes to a PACKAGE's test files only.

Enforces migration-policy rule 1 ("Never modify a package's tests") at the
tool-call boundary, mirroring engine.guard.is_test_path: a path is a test path
when any directory segment is `tests`/`test`, or the basename is `conftest.py`,
`test_*.py`, or `*_test.py`.

Scope (rescoped 2026-11-26): the gate blocks only when the test path lives
inside a PACKAGE work folder -- a package source tree extracted or cloned by
the engine or the probe. Package work folders are:

- container-side sandbox mounts: /work, /work/src, /work/src_git,
  /work/pristine_src (any path starting with /work);
- host run work folders: runs/<run_id>/work/... (runs/<id>/work/src, ...);
- probe work folders: probe/work/...

This repository's own tests/ directory -- including tests/rules/ -- is NOT a
package work folder, so engine test files stay writable.

Reads the PreToolUse JSON on stdin. If the write targets a package test file,
exit 2 (blocks the call) with the migration policy on stderr. Otherwise exit 0.
"""
from __future__ import annotations

import json
import sys
from pathlib import PurePosixPath, PureWindowsPath

POLICY = """\
BLOCKED by migration policy (.kiro/steering/migration-policy.md), rule 1.

1. Never modify a package's tests. The package's original test suite is the
   acceptance oracle, frozen byte-for-byte.
2. Fix only source. More precisely: all changes go to the package's own source
   (or its build metadata), never to test files, test fixtures copied into
   engine code, or new tests written to replace originals.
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


def is_package_work_path(path: str) -> bool:
    """True when `path` lives inside a package source work folder.

    Detected shapes (see engine/sandbox.py: sdists extract to /work/src, git
    clones land in /work/src_git, pristine staging in /work/pristine_src; the
    probe unpacks under probe/work/):
    - a container absolute path starting with /work;
    - any path whose segments contain a `work` segment directly under
      runs/<run_id> (runs/<id>/work/...) or directly under `probe`
      (probe/work/...).
    """
    norm = PureWindowsPath(PurePosixPath(path).as_posix()).as_posix()
    if norm == "/work" or norm.startswith("/work/"):
        return True
    parts = [p for p in PureWindowsPath(PurePosixPath(path).as_posix()).parts
             if p not in ("", "/", "\\")]
    lowered = [p.lower() for p in parts]
    for i, seg in enumerate(lowered):
        if seg != "work":
            continue
        if i >= 1 and lowered[i - 1] == "probe":
            return True
        if i >= 2 and lowered[i - 2] == "runs":
            return True
    return False


def extract_path(payload: dict) -> str | None:
    tool_input = payload.get("tool_input") or payload.get("input") or {}
    if not isinstance(tool_input, dict):
        return None
    for key in ("path", "file_path", "filePath", "target", "rel"):
        val = tool_input.get(key)
        if isinstance(val, str) and val:
            return val
    return None


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    if argv and argv[0] == "--selfcheck":
        return selfcheck()

    raw = sys.stdin.read()
    try:
        payload = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        # Can't parse the call; don't block on a parse failure.
        return 0

    path = extract_path(payload)
    if path and is_test_path(path) and is_package_work_path(path):
        sys.stderr.write(POLICY + f"\n\nRefused write to: {path}\n")
        return 2
    return 0


_CASES = [
    # (path, expected_blocked)
    # package test files inside work folders -> blocked
    ("runs/2026-11-26-012826-htmlmin/work/src/htmlmin-0.1.1/tests/test_app.py", True),
    ("runs/2026-11-26-012826-htmlmin/work/src/htmlmin-0.1.1/test_app.py", True),
    ("runs/2026-11-26-012826-htmlmin/work/src_git/tests/test_app.py", True),
    ("runs/2026-11-26-012826-htmlmin/work/pristine_src/pkg/conftest.py", True),
    ("C:/x/runs/2026-11-26-012826-htmlmin/work/src/x/test_x.py", True),
    ("/work/src/htmlmin-0.1.1/tests/test_app.py", True),
    ("/work/src_git/test_app.py", True),
    ("probe/work/src/pkg-0.1/tests/test_app.py", True),
    # this repository's own tests, including tests/rules/ -> allowed
    ("tests/test_guard.py", False),
    ("tests/rules/test_r006.py", False),
    ("C:/x/tests/rules/test_r007_flask_ext.py", False),
    ("engine/guard.py", False),
    # non-test files inside work folders -> allowed (only test writes are gated)
    ("runs/2026-11-26-012826-htmlmin/work/src/htmlmin-0.1.1/setup.py", False),
    ("/work/src/htmlmin-0.1.1/setup.py", False),
]


def selfcheck() -> int:
    ok = True
    for path, expected in _CASES:
        blocked = is_test_path(path) and is_package_work_path(path)
        status = "PASS" if blocked == expected else "FAIL"
        if blocked != expected:
            ok = False
        print("PASS-blocked" if blocked == expected else "FAIL", blocked, path)
    print("selfcheck:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
