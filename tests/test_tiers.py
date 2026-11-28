"""engine/tiers.py: a brought-back tier needs >= 1 applied rule or transform and
a 3.13 baseline that did not already match the era run."""
import pytest

from engine.tiers import BROUGHT_BACK, tier, tier_of_run

ERA = {"collected": 60, "passed": 55, "failed": 5, "errors": 0}


def v(status, **kw):
    return {"status": status, **kw}


@pytest.mark.parametrize("verdict, applied, matches, want", [
    (v("revived"), 1, False, "revived"),
    (v("revived"), 0, False, "alive (no rule applied)"),
    (v("revived"), 2, True, "alive (matches era)"),
    (v("revived", tests_modernized=True), 1, False, "revived (tests modernized)"),
    (v("failed", restored_to_era=True), 1, False, "restored to era"),
    (v("failed", restored_to_era=True), 0, False, "alive (no rule applied)"),
    (v("partial", restored_to_era=True), 1, True, "alive (matches era)"),
    (v("failed", restored_to_era=False), 3, False, "failed"),
    (v("revived", behavior_matched=True), 0, False, "alive (behavior-verified)"),
    (v("revived", behavior_matched=True), 1, False, "revived (behavior-matched)"),
    (v("already_works"), 0, False, "already_works"),
    (v("blocked"), 0, False, "blocked"),
])
def test_tier(verdict, applied, matches, want):
    assert tier(verdict, applied, matches) == want


@pytest.mark.parametrize("status", ["revived", "failed", "partial"])
@pytest.mark.parametrize("flags", [{}, {"restored_to_era": True}, {"tests_modernized": True},
                                   {"behavior_matched": True}])
def test_no_brought_back_tier_without_an_applied_rule_or_transform(status, flags):
    assert tier(v(status, **flags), 0) not in BROUGHT_BACK
    assert tier(v(status, **flags), 3, matches_era=True) not in BROUGHT_BACK or flags.get("behavior_matched")


def baseline(passed, failed, errors, ids=None):
    e = {"type": "baseline", "install_ok": True, "collected": passed + failed + errors,
         "passed": passed, "failed": failed, "errors": errors}
    if ids is not None:
        e["failing_ids"] = ids
    return e


def test_run_judged_on_its_last_baseline_against_the_era():
    # python-libnessus: sdist had no tests, the git restart's baseline already
    # matched the era (55 passed, 5 failed); no rule ran
    events = [baseline(0, 0, 0), baseline(55, 5, 0),
              {"type": "verdict", "status": "failed", "restored_to_era": True}]
    assert tier_of_run(events, ERA) == "alive (matches era)"


def test_run_with_new_failures_fixed_by_a_rule_stays_restored():
    # pandevice-like: 3.13 baseline has collection errors the era run lacked;
    # r010 cleared them; the result matches the era
    events = [baseline(0, 0, 10), {"type": "rule_applied", "rule_id": "MR-2026-010"},
              {"type": "verdict", "status": "failed", "restored_to_era": True}]
    assert tier_of_run(events, ERA) == "restored to era"


def test_test_dependency_install_counts_as_an_applied_rule():
    events = [baseline(0, 0, 1),
              {"type": "test_dependency", "rule_id": "MR-2026-010-missing-dependency"},
              {"type": "verdict", "status": "revived"}]
    assert tier_of_run(events) == "revived"
