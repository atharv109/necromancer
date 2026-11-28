"""Frozen data models shared across the c001 behavior-match stages.

These dataclasses are the pure-data boundaries between the capability's four
stages: generation yields a `CallScript`, recording yields a `Recording`,
replay yields `ReplayedCall`s, and the verdict is a `BehaviorVerdict`. They
carry no behavior and no RULE_ID; c001 is a verification capability, not a
migration rule. Field definitions follow design.md's Data Models section
exactly.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Call:
    """One rendered public-API call line with a stable identity.

    `index` is a 1-based identity preserved across Record and Replay; `text`
    is the single rendered call line, e.g. ``pkg.f(0, "x")``.
    """

    index: int
    text: str


@dataclass(frozen=True)
class CallScript:
    """A generated script of bare public-API calls.

    `module_name` is the public top-level module the calls target, `calls` is
    the ordered tuple of `Call` records, and `text` is the full rendered Python
    file (one bare call per line, no assertions or comparisons).
    """

    module_name: str
    calls: tuple[Call, ...]
    text: str
    imports: tuple[str, ...] = ()  # submodules the driver imports first (pkg.sub)


@dataclass(frozen=True)
class RecordedResult:
    """The deterministic outcome of a single call.

    `kind` is ``"value"`` or ``"raised"``. `repr` holds ``stable_repr(value)``
    when `kind == "value"`, and ``f"{ExcType}: {msg}"`` when `kind == "raised"``.
    """

    kind: str
    repr: str


@dataclass(frozen=True)
class Recording:
    """The frozen release-era oracle: the kept, reproducible calls.

    `kept_calls` is an ordered tuple of ``(index, call_text, RecordedResult)``
    triples (index order); `dropped_count` is the number of calls removed by the
    nondeterminism filter.
    """

    module_name: str
    kept_calls: tuple[tuple[int, str, RecordedResult], ...]
    dropped_count: int


@dataclass(frozen=True)
class ReplayedCall:
    """A kept call replayed on Python 3.13, compared to its recording.

    `matched` is true iff `replayed` equals `recorded` (a Behavior_Match).
    """

    index: int
    recorded: RecordedResult
    replayed: RecordedResult
    matched: bool


@dataclass(frozen=True)
class BehaviorVerdict:
    """The decision over a Recording and its replay results.

    `status` is the schema status (``"revived"`` / ``"failed"``);
    `report_status` is the human label (``"revived (behavior-matched)"`` or
    ``"failed"``). `kept`, `matched`, and `dropped` are always reported.
    `first_mismatch` is ``{"index", "call", "recorded", "replayed"}`` only on a
    mismatch failure, else ``None``.
    """

    status: str
    report_status: str
    kept: int
    matched: int
    dropped: int
    first_mismatch: dict | None
    reason: str
