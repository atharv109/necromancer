"""Behavior_Verdict decision and payload shaping (Req 6).

Pure decision over a Recording and its replay results: emit ``revived
(behavior-matched)`` iff every Kept_Call matched AND at least ten calls were
kept; otherwise ``failed``, naming the first mismatching call on a mismatch and
stating the kept count on a too-few-kept failure. The payload always reports the
kept, matched, and dropped counts. This module is not a migration rule and
defines no RULE_ID.
"""
from __future__ import annotations

from .model import BehaviorVerdict, Recording, ReplayedCall

MIN_KEPT = 10


def decide(recording: Recording,
           replayed: list[ReplayedCall]) -> BehaviorVerdict:
    """Decide the Behavior_Verdict (Req 6).

    ``revived (behavior-matched)`` iff ``matched == kept`` AND ``kept >= 10``;
    otherwise ``failed``. On a mismatch (``matched < kept``) the first (lowest
    index) non-matching call is reported with both results; on a too-few-kept
    failure (``kept < 10``) the reason states the kept count regardless of
    matches. The payload always carries kept, matched, and dropped (Req 6.2).
    """
    kept = len(recording.kept_calls)
    dropped = recording.dropped_count
    ordered = sorted(replayed, key=lambda r: r.index)
    matched = sum(1 for r in ordered if r.matched)
    call_text = {index: call for index, call, _res in recording.kept_calls}
    # Calls that raise are evidence too, but a recording of nothing but errors
    # (e.g. every call an AttributeError on a name the module never exposes)
    # "matches" trivially; at least MIN_KEPT kept calls must return a value.
    returned = sum(1 for _i, _c, res in recording.kept_calls if res.kind == "value")

    if matched == kept and kept >= MIN_KEPT and returned >= MIN_KEPT:
        return BehaviorVerdict(
            status="revived",
            report_status="revived (behavior-matched)",
            kept=kept, matched=matched, dropped=dropped,
            first_mismatch=None,
            reason=(f"all {kept} kept public-API calls behave on Python 3.13 "
                    f"exactly as recorded in the release era "
                    f"({dropped} nondeterministic call(s) dropped)"))

    first_mismatch = None
    for r in ordered:
        if not r.matched:
            first_mismatch = {
                "index": r.index,
                "call": call_text.get(r.index, ""),
                "recorded": r.recorded.repr,
                "replayed": r.replayed.repr,
            }
            break

    if kept < MIN_KEPT:
        reason = (f"too few reproducible calls: only {kept} call(s) were kept "
                  f"(need at least {MIN_KEPT}); {matched} matched, "
                  f"{dropped} dropped")
    elif matched == kept:
        reason = (f"only {returned} of {kept} kept calls returned a value (need at "
                  f"least {MIN_KEPT}); a recording of raised errors proves nothing")
    else:
        idx = first_mismatch["index"] if first_mismatch else "?"
        reason = (f"behavior mismatch: {matched} of {kept} kept calls matched; "
                  f"first mismatch at call {idx}")

    return BehaviorVerdict(
        status="failed",
        report_status="failed",
        kept=kept, matched=matched, dropped=dropped,
        first_mismatch=first_mismatch,
        reason=reason)
