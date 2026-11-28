"""Report tiers, and the rule for a "brought back" tier.

A run is brought back (revived, revived (tests modernized), revived
(behavior-matched), restored to era) only when the engine changed something: at
least one applied rule or test transform. When an era baseline exists, the 3.13
baseline must also have had failures the era run did not: if it already matched
the era, nothing was brought back. Such runs get an "alive" tier instead.
The schema status is never changed; the tier is an additive verdict field.
"""
from __future__ import annotations

from engine.restore import restored_to_era

BROUGHT_BACK = ("revived", "revived (tests modernized)", "revived (behavior-matched)",
                "restored to era")
ALIVE = ("alive (matches era)", "alive (behavior-verified)", "alive (no rule applied)")
TIERS = BROUGHT_BACK + ALIVE + ("partial", "failed", "blocked", "already_works")


def baseline_matches_era(baseline: dict, era: dict) -> bool:
    """True if the 3.13 baseline (before any rule) has no failure the era run lacked."""
    run = {"after": {k: baseline.get(k, 0) for k in ("passed", "failed", "errors")}}
    ids = baseline.get("failing_ids")
    if ids is not None and len(ids) == baseline.get("failed", 0) + baseline.get("errors", 0):
        run["failing_ids"] = ids
    return restored_to_era(run, era)


def tier(verdict: dict, applied: int, matches_era: bool = False) -> str:
    """The tier of a verdict. `applied`: rules plus test transforms applied in the
    run. `matches_era`: the run's 3.13 baseline already matched its era run."""
    status = verdict["status"]
    if verdict.get("behavior_matched"):
        return "revived (behavior-matched)" if applied else "alive (behavior-verified)"
    brought = status == "revived" or (status in ("failed", "partial")
                                      and verdict.get("restored_to_era"))
    if not brought:
        return status
    if matches_era:
        return "alive (matches era)"
    if not applied:
        return "alive (no rule applied)"
    if status == "revived":
        return "revived (tests modernized)" if verdict.get("tests_modernized") else "revived"
    return "restored to era"


def applied_count(events: list[dict], verdict: dict) -> int:
    # a test_dependency event is r010's test-only install: a rule application too
    return (sum(e["type"] == "rule_applied"
                or (e["type"] == "test_dependency" and bool(e.get("rule_id")))
                for e in events)
            + len(verdict.get("modernize_transforms") or []))


def tier_of_run(events: list[dict], era: dict | None = None) -> str | None:
    """Tier of a recorded run from its events (for runs written before the engine
    stamped `tier` on the verdict). None if the run has no verdict."""
    verdict = next((e for e in reversed(events) if e["type"] == "verdict"), None)
    if verdict is None:
        return None
    baseline = next((e for e in reversed(events) if e["type"] == "baseline"), None)
    matches = bool(era and baseline and baseline.get("install_ok", True)
                   and baseline_matches_era(baseline, era))
    return tier(verdict, applied_count(events, verdict), matches)
