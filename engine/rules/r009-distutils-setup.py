"""r009-distutils-setup: distutils removed in Python 3.12 (PEP 632) -> setuptools.

Scope: PEP 632 removed the `distutils` standard-library package in Python 3.12,
and it remains absent in Python 3.13. A package whose `setup.py` imports from
`distutils` fails at build time with `No module named 'distutils'` (or a
submodule form such as `No module named 'distutils.core'`). setuptools ships
drop-in, behavior-identical re-exports for the common `setup.py` entry points
(`setup`, `Extension`), so a package that fails only because `distutils` is gone
is revived by rewriting those imports to their setuptools equivalents.

This rule edits ONLY the package's own `setup.py` at the source root, and only
the exact mapped `from distutils … import …` forms recorded in IMPORT_MAP.
Everything outside those mapped import forms goes to the refuse path: a
`distutils` import in any other file, or a `setup.py` `distutils` form the table
does not cover (for example `import distutils`, `from distutils import core`,
`from distutils.command.build_ext import build_ext`, or a
`distutils.core.setup(...)` call-site usage), is left byte-for-byte unchanged.
The rule refuses rather than half-fixes; it never widens scope to force a pass.

Spec: .kiro/specs/r009-distutils-setup/
"""

from __future__ import annotations

import re

from engine.guard import is_test_path

RULE_ID = "MR-2026-009-distutils-setup"
TITLE = ("distutils removed in Python 3.12 (PEP 632) -> setuptools equivalents "
         "in setup.py")
SPEC_PATH = ".kiro/specs/r009-distutils-setup/"

# IMPORT_MAP: the rule's single source of truth for what it may rewrite -- an
# ordered table of (Distutils_Import_Form -> Setuptools_Equivalent) pairs, the
# analog of r006's Mapping_Table. Each entry pairs a line-anchored, narrow,
# whitespace-tolerant pattern with the exact setuptools replacement line.
#
# Each pattern is anchored to a whole line (`^...$` with re.MULTILINE) and
# tolerates leading/trailing and inter-token whitespace, but only the exact
# imported-name shapes below match: a trailing alias (`as ...`), an extra
# imported name, or any other name list falls through to the refuse path. The
# imported-name list and its order are preserved exactly by the replacement.
#
# Ordering matters: the two-name `distutils.core` form is listed (and applied)
# BEFORE the single-name `setup` form so the bare single-name pattern can never
# mis-rewrite a two-name line. This mirrors how r006 orders its `quote=True`
# pattern before its no-quote pattern. The patterns themselves are also anchored
# so the single-name `setup` pattern does not match a `setup, Extension` line.
IMPORT_MAP = (
    # from distutils.core import setup, Extension -> from setuptools import setup, Extension
    (
        re.compile(
            r"^([ \t]*)from[ \t]+distutils\.core[ \t]+import[ \t]+setup[ \t]*,[ \t]*Extension[ \t]*$",
            re.MULTILINE,
        ),
        r"\1from setuptools import setup, Extension",
    ),
    # from distutils.core import setup -> from setuptools import setup
    (
        re.compile(
            r"^([ \t]*)from[ \t]+distutils\.core[ \t]+import[ \t]+setup[ \t]*$",
            re.MULTILINE,
        ),
        r"\1from setuptools import setup",
    ),
    # from distutils.extension import Extension -> from setuptools import Extension
    (
        re.compile(
            r"^([ \t]*)from[ \t]+distutils\.extension[ \t]+import[ \t]+Extension[ \t]*$",
            re.MULTILINE,
        ),
        r"\1from setuptools import Extension",
    ),
)


# Captures the quoted module name out of a "No module named '<mod>'" error,
# mirroring r006's matcher style. The capture group holds the full dotted module
# path (e.g. `distutils`, `distutils.core`) so matches() can test it against the
# `distutils` package.
_NO_MODULE_RE = re.compile(r"No module named '([^']+)'")


def matches(error_text, owner_file=None):
    """Return True only for a missing-`distutils` build error owned by setup.py.

    Parse the quoted module name out of `No module named '<mod>'` and decide
    whether it is the `distutils` package or one of its submodules. The test is
    word-correct -- exactly `distutils`, or a name starting with the `distutils.`
    prefix -- so the package itself and its dotted submodules match while an
    unrelated name that merely begins with the letters `distutils` (hypothetically
    `distutilsfoo`) does not:

    - `No module named 'distutils'` -> candidate (Req 1.1);
    - a submodule form such as `No module named 'distutils.core'` or
      `No module named 'distutils.extension'` -> candidate (Req 1.2);
    - an `imp` error (`No module named 'imp'`), or any unrelated failure such as
      `invalid mode: 'U'`, or any error with no quoted module -> False (Req 1.3).

    A candidate `distutils` error is then gated on the owning file so r009 and
    r010 split it (Req 6). The `distutils` error can be raised by `setup.py` at
    build time (r009's side) or by package source at runtime (r010's side), so
    the optional `owner_file` -- forwarded by the runner through the shared
    `first_matching_rule(error_text, owner_file=None)` -- narrows the claim:

    - `owner_file` is None -> True, preserving today's behavior as a documented
      fallback so nothing regresses when the owner cannot be determined
      (Req 6.4);
    - the owner is `setup.py` at the source root (`owner == "setup.py"`) -> True;
      r009 owns the build-time import it rewrites in place (Req 6.2);
    - the owner is a test file (`is_test_path` true) -> False, leaving a test-file
      distutils import to r010's test-dependency branch (Req 6.3);
    - otherwise the owner is package source (non-setup.py, non-test) -> False,
      leaving it to r010 which adds `setuptools` to `install_requires` (Req 6.3).

    The owner path is normalized to forward slashes before the checks, so a
    nested `tools/setup.py` is NOT the root `setup.py` and does not claim the
    error. The second parameter is optional and additive: it only narrows the
    `distutils` claim and does NOT change `apply`, which still edits only
    `setup.py`. Matching is otherwise independent of which submodule failed:
    matches() only decides this is a missing-`distutils` build error owned by
    `setup.py` and claims it; apply() then decides what it can actually rewrite.
    """
    match = _NO_MODULE_RE.search(error_text)
    if match is None:
        return False
    module = match.group(1)
    if not (module == "distutils" or module.startswith("distutils.")):
        return False

    if owner_file is None:
        # Documented fallback: owner unknown -> preserve the pre-split claim so
        # nothing regresses when the owner cannot be determined (Req 6.4).
        return True
    owner = owner_file.replace("\\", "/")
    if owner == "setup.py":
        # setup.py at the source root is r009's side of the split (Req 6.2).
        return True
    if is_test_path(owner):
        # A test-file distutils import goes to r010's test-dependency branch,
        # not r009 (Req 6.3).
        return False
    # Package source (non-setup.py, non-test) -> r010's side of the split, which
    # adds setuptools to install_requires (Req 6.3).
    return False


# The single file this rule ever touches. A `distutils` import failure surfaces
# at build time -- setup.py runs before any requirement is installed and
# setuptools is already present in every modern build environment -- so the fix
# is a source rewrite of setup.py, not an install-requirement addition. The rule
# never iterates or rewrites any other file (Req 3.1/3.3).
_SETUP_PY = "setup.py"


def apply(src_dir, ctx=None):
    """Rewrite mapped `distutils` imports in the package's own `setup.py`.

    Scope is a single file: the rule only ever resolves, reads, and (when
    changed) writes `setup.py` at the source root. A `distutils` import or usage
    in any file OTHER than `setup.py` is never iterated -- the rule holds the
    single relpath `_SETUP_PY` and never enumerates the tree -- so that file is
    left byte-for-byte unchanged and no change is reported (Req 3.1/3.3).

    The rewrite is structural refusal, not a separate branch: each IMPORT_MAP
    pattern is applied in order -- the two-name `distutils.core` form before the
    single-name `setup` form so the bare pattern cannot mis-rewrite a two-name
    line -- and each matches line-anchored on its own line, preserving the
    imported-name list and its order exactly (Req 2.1/2.2/2.3). Refusal is a
    property of that loop, not a guessing branch bolted onto it: a `setup.py`
    `distutils` form the table does not cover (for example `import distutils`,
    `from distutils import core`,
    `from distutils.command.build_ext import build_ext`, or a call-site
    `distutils.core.setup(...)` usage) matches no pattern, so `new` stays equal
    to the text read, the file is left byte-for-byte unchanged, and it is refused
    rather than guessed at (Req 3.2/3.3/4.2). No special-case branch is added for
    unmapped forms -- doing so would be the half-fix the policy forbids.

    When the transformed text differs from the text read, it is written back
    through the guarded `src_dir.write` and `"setup.py"` is recorded in the
    changed list; when identical, no write happens and the file is left
    byte-for-byte unchanged (Req 2.4/5.1/5.2). Returns the accumulated list of
    changed relative paths (empty when nothing changed).
    """
    changed = []
    # Refuse cleanly when the package has no setup.py: no change, empty list.
    if not src_dir.exists(_SETUP_PY):
        return changed
    # Defensive: setup.py is non-test build source, but honor the guard
    # uniformly -- never read or rewrite a test path (Req 4.1).
    if src_dir.is_test(_SETUP_PY):
        return changed

    text = src_dir.read(_SETUP_PY)
    new = text
    # Apply the mapped rewrites in IMPORT_MAP order. An unmapped form matches no
    # pattern and leaves `new` unchanged, which is the refuse path (Req 4.2).
    for pattern, replacement in IMPORT_MAP:
        new = pattern.sub(replacement, new)

    if new != text:
        src_dir.write(_SETUP_PY, new)
        changed.append(_SETUP_PY)
    return changed
