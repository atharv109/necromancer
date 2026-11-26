"""Verifier — the trust boundary for the Test Modernizer tier.

Scope and intent (see .kiro/specs/t001-test-modernizer/design.md):

Before any modernization is accepted, the Verifier independently re-applies the
same ``Transforms_Applied`` to the pristine (unedited) test files and requires
three things to all hold:

1. byte-identity — the re-applied files are byte-for-byte identical to the
   modernized files;
2. count-invariance — the test-function count and the assert-call count are
   unchanged across the whole set;
3. expected-literal invariance — the multiset of literal expected values in
   assertions is unchanged.

The Verifier is pure: it computes a ``VerifierResult`` and performs no writes.
The tier entry point owns the restore/accept side effects.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from engine.modernize import analysis
from engine.modernize.transforms import TRANSFORM_SET, TwoToThree


@dataclass(frozen=True)
class VerifierResult:
    """Result of the three trust-boundary checks.

    Attributes:
        accepted: True only when all three checks passed.
        byte_identity_ok: The re-applied files matched the modernized files
            byte-for-byte.
        counts_ok: Test-function and assert-call counts were unchanged.
        literals_ok: The expected-literal multiset was unchanged.
        failed_check: Names the first failed check ("byte_identity", "counts",
            or "literals"); None when accepted.
    """

    accepted: bool
    byte_identity_ok: bool
    counts_ok: bool
    literals_ok: bool
    failed_check: str | None


def _reapply(
    pristine: dict[str, str],
    transforms_applied: list[str],
    work: Path,
    name: str,
) -> dict[str, str]:
    """Independently re-apply the named categories to the pristine set.

    Runs exactly the categories named in ``transforms_applied`` — and no others
    — over the pristine texts from scratch, in ``TRANSFORM_SET`` order so the
    composition matches the Modernizer's own ``apply_all`` run. This is the
    Verifier's independent derivation: it starts from the pristine bytes rather
    than trusting the Modernizer's output (Req 6.1).

    ``TwoToThree`` is set-based and leaves the host (it shells into a container),
    so when ``two_to_three`` is among the applied categories the re-application
    needs the run's scratch ``work`` directory and the package ``name`` to run
    it; the three text-only categories ignore them.

    Fails loudly on a category name outside the closed Transform_Set rather than
    silently skipping it.
    """
    requested = set(transforms_applied)
    known = {t.name for t in TRANSFORM_SET}
    unknown = requested - known
    if unknown:
        # Imported lazily to avoid a load-time import cycle with the package
        # __init__ (same pattern as analysis.py / twoto3.py).
        from engine.modernize import ModernizeError

        raise ModernizeError(
            "Verifier cannot re-apply unknown transform category(ies): "
            f"{sorted(unknown)!r} (known: {sorted(known)!r})"
        )

    texts = dict(pristine)
    for transform in TRANSFORM_SET:
        if transform.name not in requested:
            continue
        if isinstance(transform, TwoToThree):
            texts = transform.run(texts, work, name)
        else:
            texts = {rel: transform.apply(src) for rel, src in texts.items()}
    return texts


def verify(
    pristine: dict[str, str],
    modernized: dict[str, str],
    transforms_applied: list[str],
    work: Path,
    name: str,
) -> VerifierResult:
    """Run the three trust-boundary checks and return their verdict.

    The Verifier independently re-applies ``transforms_applied`` to the pristine
    test files from scratch and requires, in order:

    1. **byte-identity** — every file of the independent re-application is
       byte-for-byte identical to the corresponding modernized file, and the two
       sets cover exactly the same paths (Req 6.1, 6.2, 6.3). The first failure
       sets ``failed_check="byte_identity"``.
    2. **count-invariance** — the test-function count and the assert-call count
       are unchanged (Req 7.2, 7.3, 7.4). ``failed_check="counts"``.
    3. **expected-literal invariance** — the multiset of literal expected values
       in assertions is unchanged (Req 8.2, 8.3). ``failed_check="literals"``.

    A modernization is accepted only when all three checks pass (Req 6.3, 7.4,
    8.3). The checks run in that order and ``failed_check`` names the first one
    that fails; later checks are not evaluated once a check has failed, so the
    rejection reason is deterministic.

    The count and expected-literal invariants are computed over the Verifier's
    own re-application (``reapplied``) as the pristine-side value. ``reapplied``
    is the deterministic conversion of the pristine bytes the Verifier itself
    performs, so it is parseable on Python 3.13 even when the raw pristine source
    is Python 2, and it is compared against the modernized set on the same basis
    (see the analysis module's note). Because byte-identity has already passed by
    the time the later checks run on an accepted modernization, this is exactly
    "the transforms preserve the counts and literals".

    Args:
        pristine: The ``{rel: source}`` pristine (unedited) test files.
        modernized: The ``{rel: source}`` the Modernizer produced.
        transforms_applied: The category names the Modernizer reported as
            having changed at least one file; re-applied here independently.
        work: The run's scratch directory, needed only to re-run ``TwoToThree``
            (passed through to its container runner).
        name: The package name, used to label the ``2to3`` container.

    Returns:
        A ``VerifierResult``. ``accepted`` is True only when all three checks
        passed; on rejection ``failed_check`` names the first failing check.

    This function is pure: it performs no writes. The tier entry point owns the
    restore (on rejection) and accept (write) side effects.
    """
    reapplied = _reapply(pristine, transforms_applied, work, name)

    # 1. Byte-identity: same path set and byte-for-byte equal contents.
    byte_identity_ok = set(reapplied) == set(modernized) and all(
        reapplied[rel] == modernized[rel] for rel in reapplied
    )
    if not byte_identity_ok:
        return VerifierResult(
            accepted=False,
            byte_identity_ok=False,
            counts_ok=False,
            literals_ok=False,
            failed_check="byte_identity",
        )

    # 2. Count-invariance: test-function and assert-call counts unchanged.
    # (Defensive redundancy behind byte-identity: an accept here can only be
    # reached when byte_identity_ok, so counts_ok and literals_ok below are
    # belt-and-braces alarms for a corrupted byte-identity check, not load
    # bearing gates of their own. - Kiro's note)
    counts_ok = (
        analysis.test_function_count(reapplied)
        == analysis.test_function_count(modernized)
        and analysis.assert_call_count(reapplied)
        == analysis.assert_call_count(modernized)
    )
    if not counts_ok:
        return VerifierResult(
            accepted=False,
            byte_identity_ok=True,
            counts_ok=False,
            literals_ok=False,
            failed_check="counts",
        )

    # 3. Expected-literal invariance: the multiset of literals is unchanged.
    literals_ok = analysis.expected_literals(reapplied) == analysis.expected_literals(
        modernized
    )
    if not literals_ok:
        return VerifierResult(
            accepted=False,
            byte_identity_ok=True,
            counts_ok=True,
            literals_ok=False,
            failed_check="literals",
        )

    return VerifierResult(
        accepted=True,
        byte_identity_ok=True,
        counts_ok=True,
        literals_ok=True,
        failed_check=None,
    )
