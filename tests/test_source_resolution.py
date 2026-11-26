"""Git-tag lookup tests (pure parts) for engine/source.py."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.source import candidate_refs, pick_ref


def test_candidate_refs_cover_the_three_shapes():
    assert candidate_refs("1.1.0", "unittest2") == ["v1.1.0", "1.1.0", "unittest2-1.1.0"]


def test_pick_ref_matches_v_prefixed_and_bare_tags():
    refs = ["refs/heads/main", "refs/tags/1.1.2", "refs/tags/v0.5.0"]
    assert pick_ref(refs, "1.1.2", "pkg") == "1.1.2"
    assert pick_ref(refs, "0.5.0", "pkg") == "v0.5.0"


def test_pick_ref_name_prefixed_tag():
    refs = ["refs/tags/pkg-2.0.0"]
    assert pick_ref(refs, "2.0.0", "pkg") == "pkg-2.0.0"


def test_pick_ref_returns_none_when_no_tag_matches():
    refs = ["refs/heads/main", "refs/tags/latest"]
    assert pick_ref(refs, "1.2.3", "pkg") is None


# --- test-runner fallback plumbing (runner field + unittest counting) ---

def test_counts_of_parses_unittest_summary():
    from engine.runner import counts_of
    assert counts_of("Ran 23 tests in 0.014s\nFAILED (failures=3, errors=1)") == {
        "passed": 19, "failed": 3, "errors": 1}
    assert counts_of("Ran 10 tests in 0.001s\nOK") == {
        "passed": 10, "failed": 0, "errors": 0}
    # pytest output still wins when present
    assert counts_of("no tests ran in 1.60s\n===RUNNER===pytest") == {
        "passed": 0, "failed": 0, "errors": 0}


def test_runner_of_marker():
    from engine.runner import runner_of
    assert runner_of("===RUNNER===pytest\n===DONE===") == "pytest"
    assert runner_of("x\n===RUNNER===unittest\n===PTN==test*.py") == "unittest"
    assert runner_of("no marker at all") == "pytest"
    assert runner_of("===RUNNER===bogus") == "pytest"


def test_counts_of_prefers_pytest_summary():
    from engine.runner import counts_of
    out = "5 failed, 2 passed in 0.1s\n===EMPTY==\nRan 7 tests in 0.01s\nOK"
    # pytest summary exists -> parsed; unittest tail ignored
    assert counts_of(out)["passed"] == 2 and counts_of(out)["failed"] == 5
