"""Test Modernizer tier — the only path allowed to change a package's tests.

Scope and intent (see .kiro/specs/t001-test-modernizer/ and
.kiro/steering/migration-policy.md):

- This tier runs ONLY in the Blocked_By_Test condition: the revive loop has no
  further source-only rule available and the first unresolved error's file is a
  test file. Everywhere else the frozen-oracle policy holds and
  ``engine/guard.py`` refuses writes to tests.
- It applies exactly four deterministic transform categories (Alias_Rename,
  Two_To_Three, Moved_Import, Open_Mode) and nothing else. Every transform is a
  pure rename or syntax normalization that never changes what a test asserts.
- The Verifier is the trust boundary: a modernization is accepted only when an
  independent re-application is byte-identical and the test-function count,
  assert-call count, and expected-literal multiset are all unchanged. On any
  failed check the pristine tests are restored and the run stays blocked.
- The tier emits data (``ModernizeResult``); the runner owns the ``EventWriter``
  call, preserving the single-writer discipline.

This module defines the tier entry point, the shared ``ModernizeError``
exception, and the ``ModernizeResult`` dataclass. The transform/verifier logic
is implemented in the sibling modules.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from engine.modernize import transforms, verifier
from engine.modernize.verifier import VerifierResult


class ModernizeError(RuntimeError):
    """Raised when the Modernizer cannot operate correctly.

    The tier fails loudly and makes no partial change: an unresolvable pristine
    test set, an unrunnable 2to3 container, or a requested fixer outside the
    closed subset all raise this error with a descriptive message rather than
    guessing or half-fixing.
    """


@dataclass(frozen=True)
class ModernizeResult:
    """Outcome of one modernization attempt, returned to the runner.

    Attributes:
        accepted: True when the Verifier accepted the modernization and the
            modernized test files were written.
        transforms_applied: The subset of the four Transform_Set category names
            whose application changed at least one test file, in fixed order.
            Empty when nothing changed or when the attempt was rejected.
        reason: Names the failed check when rejected ("byte_identity",
            "counts", or "literals"); None on acceptance.
        checks: The ``VerifierResult`` detail, or None when the Verifier did
            not run.
    """

    accepted: bool
    transforms_applied: list[str]
    reason: str | None
    checks: VerifierResult | None


def _write_test_files(tree, files: dict[str, str]) -> None:
    """Write accepted modernized test files back under the source tree.

    This is the tier's single, sanctioned, test-only write seam. It is the
    inverse of ``SourceTree.write``'s guard (which refuses every test path):
    the Modernizer is the only place in the codebase allowed to write test
    files, so it does NOT route through ``SourceTree.write``.

    This is the audited test-only write path (task 9.2). It fails loudly with
    ``ModernizeError`` on any violation rather than silently skipping a file,
    and it never routes through ``SourceTree.write`` (whose guard refuses every
    test path and must stay strict). The invariants it enforces:

    - **test-only restriction** (Req 1.4): refuse any ``rel`` where
      ``tree.is_test(rel)`` is false — the exact inverse of the source guard.
      This is the only place in the codebase allowed to write a test file.
    - **path confinement** identical to ``SourceTree._resolve``: reject absolute
      ``rel`` paths, resolve ``tree.root / rel``, and refuse any path that
      escapes ``tree.root`` (``is_relative_to``). The parent directory is
      resolved and re-checked so a ``..`` segment or a symlinked parent cannot
      carry the write outside the root.
    - **symlink defense**: refuse to write through a destination that already
      exists as a symlink, so a planted link cannot redirect the bytes to an
      arbitrary location outside the tree.
    - **explicit ``encoding="utf-8", newline=""``** on every write (Req 12.3) so
      content round-trips byte-for-byte, including non-ASCII, with no line-ending
      translation.

    Args:
        tree: the live ``SourceTree`` over the package source.
        files: ``{rel: text}`` of the modernized test files to write.

    Raises:
        ModernizeError: ``rel`` is not a test path, is absolute, or resolves
            outside ``tree.root`` (directly or via a symlinked parent).
    """
    root = Path(tree.root).resolve()
    for rel, text in files.items():
        # Test-only restriction (Req 1.4): the inverse of the source guard.
        if not tree.is_test(rel):
            raise ModernizeError(
                f"modernizer refusing to write non-test file {rel!r}")

        # Reject absolute rels: `root / abs` silently discards `root`, which
        # would let an absolute path escape confinement before resolve().
        rel_path = Path(rel)
        if rel_path.is_absolute() or rel_path.drive or rel_path.anchor:
            raise ModernizeError(f"path escapes source root: {rel!r}")

        # Confinement identical to SourceTree._resolve: resolve and require the
        # result to stay under root (catches `..` traversal).
        dest = (root / rel_path).resolve()
        if not dest.is_relative_to(root):
            raise ModernizeError(f"path escapes source root: {rel!r}")

        # Confine the parent too: a symlinked parent dir could resolve the
        # final path back under root while the real bytes land elsewhere.
        parent = dest.parent
        parent.mkdir(parents=True, exist_ok=True)
        if not parent.resolve().is_relative_to(root):
            raise ModernizeError(f"path escapes source root: {rel!r}")

        # Never follow a planted symlink at the destination itself.
        if dest.is_symlink():
            raise ModernizeError(
                f"modernizer refusing to write through symlink {rel!r}")

        dest.write_text(text, encoding="utf-8", newline="")


def _restore_test_files(tree, pristine: dict[str, str]) -> None:
    """Restore the pristine bytes for every test file in ``pristine``.

    Used on the rejection path so a modernization the Verifier refused leaves no
    trace on disk: each test file is rewritten to its pristine text (Req 9.2).
    Shares ``_write_test_files``' confinement and encoding guarantees because it
    goes through the same seam.
    """
    _write_test_files(tree, pristine)


def try_modernize(tree, ctx: dict) -> ModernizeResult:
    """Attempt one bounded, Verifier-gated modernization of the package's tests.

    Entry point for the Test Modernizer tier. The runner calls this only in the
    ``Blocked_By_Test`` condition (the first unresolved error's owner is a test
    file and no source-only rule can make progress); it returns a
    ``ModernizeResult`` and never writes the verdict event itself, keeping the
    runner's single-writer discipline (Req 1.1).

    Steps (see design.md "Data flow of one modernization attempt"):

    1. Collect the pristine **test** texts from ``ctx["pristine_texts"]``
       (``{rel: text}`` for every ``.py``) filtered by ``tree.is_test(rel)``.
       The oracle is read from the pristine snapshot captured before any rule
       ran, never off disk, so a source rule cannot have contaminated it. If
       this set is empty — unresolvable while a test break was reported — raise
       ``ModernizeError`` (Req 12.1); nothing is written.
    2. Apply the whole ``Transform_Set`` once to produce the modernized texts
       and the ordered ``transforms_applied`` list (categories that changed
       >= 1 file).
    3. Run the Verifier against ``(pristine, modernized, transforms_applied)``.
    4. On acceptance, write each modernized test file through the sanctioned
       test-only write seam and return an accepted result.
    5. On rejection, restore the pristine bytes for every test file and return a
       rejected result whose ``reason`` names the failed check
       ("byte_identity" | "counts" | "literals") (Req 9.1, 9.2, 9.3).

    Args:
        tree: the live ``SourceTree`` over the package's unpacked source;
            provides ``is_test(rel)`` and ``root``.
        ctx: the runner context dict; this tier reads ``pristine_texts``
            (``{rel: text}``), ``work`` (scratch dir for the 2to3 container),
            and ``cname`` (the package/container name).

    Returns:
        ``ModernizeResult``. Accepted: ``accepted=True``,
        ``transforms_applied`` populated, ``reason=None``. Rejected:
        ``accepted=False``, ``transforms_applied=[]``, ``reason`` names the
        failed check.

    Raises:
        ModernizeError: the pristine test set is unresolvable (Req 12.1), or a
            2to3 container / fixer-subset failure surfaced from the transforms.
    """
    pristine_texts = ctx["pristine_texts"]
    pristine_tests = {
        rel: text for rel, text in pristine_texts.items() if tree.is_test(rel)
    }
    if not pristine_tests:
        raise ModernizeError(
            "pristine test files could not be resolved: no test file is present "
            "in ctx['pristine_texts'] while a test-file break was reported")

    work = ctx["work"]
    name = ctx["cname"]

    modernized, transforms_applied = transforms.apply_all(
        pristine_tests, work, name)

    checks = verifier.verify(pristine_tests, modernized, transforms_applied, work, name)

    if not checks.accepted:
        # Rejection: discard the modernized files and restore the pristine bytes
        # so the run stays blocked with its tests byte-for-byte unchanged.
        _restore_test_files(tree, pristine_tests)
        return ModernizeResult(
            accepted=False,
            transforms_applied=[],
            reason=checks.failed_check,
            checks=checks,
        )

    # Acceptance: write the modernized test files through the sanctioned seam.
    _write_test_files(tree, modernized)
    return ModernizeResult(
        accepted=True,
        transforms_applied=transforms_applied,
        reason=None,
        checks=checks,
    )
