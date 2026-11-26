"""Two_To_Three — the named 2to3 fixer subset, run inside a container.

Scope and intent (see .kiro/specs/t001-test-modernizer/design.md):

This module will hold ``FIXER_SUBSET`` (the exact eight fixer names) and the
container runner that converts Python 2 syntax in test files. The converter is
invoked only via ``python:3.12-slim`` through ``engine/sandbox.py`` (uid 1000,
``--memory 2g --cpus 1``, ``HOME=/tmp``, only the work folder mounted); the host
never runs the converter or any package code.

A ``_validate_fixers`` guard raises ``ModernizeError`` for any requested name
outside ``FIXER_SUBSET`` so the tier cannot be widened at runtime, and the
transform runs against a scratch copy of the pristine test files so the live
source tree is never touched.

The fixer subset, the guard, and the container runner are added in later tasks.
"""
from __future__ import annotations

import shutil
from pathlib import Path

# The exact, closed set of eight 2to3 fixer names the Two_To_Three transform
# may run, and no others (Req 4.1). These are the ``lib2to3`` fixer names passed
# as ``-f <fixer>``; the guard below refuses any name outside this tuple so the
# tier cannot be widened at runtime.
FIXER_SUBSET: tuple[str, ...] = (
    "print",
    "except",
    "raise",
    "ne",
    "numliterals",
    "unicode",
    "has_key",
    "dict",
)


def _validate_fixers(requested: tuple[str, ...]) -> None:
    """Refuse any requested fixer name outside ``FIXER_SUBSET`` (Req 4.4).

    The closed subset cannot be widened at runtime: a single name outside it
    makes the whole request illegal, so the tier raises ``ModernizeError`` and
    makes no change rather than quietly running an extra fixer.
    """
    # Imported lazily to avoid a circular import: engine.modernize.__init__
    # imports from sibling modules at package load time (same pattern as
    # analysis.py).
    from engine.modernize import ModernizeError

    allowed = set(FIXER_SUBSET)
    outside = [name for name in requested if name not in allowed]
    if outside:
        raise ModernizeError(
            "Two_To_Three refuses fixer(s) outside the closed subset: "
            f"{outside!r} (allowed: {list(FIXER_SUBSET)!r})"
        )


def run_2to3_subset(
    texts: dict[str, str], work: Path, name: str
) -> dict[str, str]:
    """Convert Python 2 syntax in test files via the named 2to3 fixer subset.

    ``texts`` is the ``{rel: source}`` mapping of the *pristine* test files.
    The converter rewrites files in place inside the directory it is pointed at,
    so this function never points it at the live source tree: it copies the
    pristine test files into a fresh scratch directory under ``work``, runs the
    ``FIXER_SUBSET`` over that copy inside a ``python:3.12-slim`` container, and
    reads the converted bytes back out. The returned mapping has the same keys
    as ``texts`` with each value replaced by its converted source; the live
    source tree is untouched (Req 4.2, Req 4.3).

    Raises ``ModernizeError`` if a fixer outside the closed subset is requested
    (Req 4.4) or if the container cannot run (Req 12.2); in either case no file
    outside the throwaway scratch directory is written.
    """
    # Imported lazily to avoid a circular import (see _validate_fixers).
    from engine.modernize import ModernizeError

    _validate_fixers(FIXER_SUBSET)

    import engine.sandbox as sandbox

    scratch = (Path(work) / "_modernize2to3").resolve()
    if scratch.exists():
        shutil.rmtree(str(scratch))
    scratch.mkdir(parents=True)

    # Copy each pristine test file into the scratch tree, confining every write
    # to inside ``scratch`` (``resolve`` + ``is_relative_to``) so a crafted rel
    # cannot escape it. ``newline=""`` keeps line endings byte-exact so the
    # converter sees the pristine bytes.
    rel_by_posix: dict[str, str] = {}
    for rel, text in texts.items():
        norm = rel.replace("\\", "/")
        dest = (scratch / norm).resolve()
        if not dest.is_relative_to(scratch):
            raise ModernizeError(
                f"refusing to write test copy outside scratch dir: {rel!r}"
            )
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8", newline="")
        rel_by_posix[dest.relative_to(scratch).as_posix()] = rel

    try:
        sandbox.run_2to3_fixers(scratch, FIXER_SUBSET, name)
    except sandbox.SandboxError as exc:
        raise ModernizeError(
            f"Two_To_Three 2to3 container run failed: {exc}"
        ) from exc

    converted: dict[str, str] = {}
    for posix_rel, rel in rel_by_posix.items():
        src = (scratch / posix_rel).resolve()
        converted[rel] = src.read_text(encoding="utf-8")
    return converted
