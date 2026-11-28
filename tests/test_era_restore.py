"""Era comparison: failing test IDs, the restored_to_era verdict field, reason
extraction for errors FAIL_RE does not know, and strictly increasing event ts.

Docker-free: the sandbox and PyPI are monkeypatched as in test_runner_flow."""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import engine.cli as cli
import engine.events as events
import engine.runner as runner
import engine.sandbox as sandbox
import engine.source as source
from engine.restore import restored_to_era

# pandevice on 3.13 after r010 (tail of its real output).
PANDEVICE_OUT = """\
-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ============================
FAILED tests/test_userid.py::TestUserId::test_login - AssertionError: expecte...
1 failed, 415 passed, 620 skipped, 676 warnings in 6.88s
===RUNNER===pytest
===DONE===
"""

# tensorflow-modules baseline (tail of its real output).
TF_OUT = """\
===INSTALLFAIL===
Processing ./src/tensorflow-modules-0.0.8
INFO: pip is looking at multiple versions of tensorflow-modules to determine which version is compatible with other requirements. This could take a while.
ERROR: Could not find a version that satisfies the requirement tensorflow==2.4.1 (from tensorflow-modules) (from versions: 2.20.0rc0, 2.20.0)
[notice] A new release of pip is available: 26.2.2 -> 26.3
ERROR: No matching distribution found for tensorflow==2.4.1
"""


def ut_out(fmt):
    return ("======================================================================\n"
            "FAIL: test_login (" + fmt + ")\n"
            "----------------------------------------------------------------------\n"
            "Traceback (most recent call last):\n"
            "AssertionError: 1 != 2\n\n"
            "Ran 3 tests in 0.001s\n\nFAILED (failures=1)\n===RUNNER===unittest\n")


# ---- failing_ids_of / run_meta -------------------------------------------- #

def test_failing_ids_from_pytest_short_summary():
    assert runner.failing_ids_of(PANDEVICE_OUT) == [
        "tests/test_userid.py::TestUserId::test_login"]


def test_failing_ids_from_old_pytest_fail_prefix():
    # pytest 5.2 (era runs) writes "FAIL", not "FAILED" (python-libnessus).
    out = ("=========================== short test summary info ============================\n"
           "FAIL libnessus/test/test_b.py::TestB::test_get\n"
           "1 failed, 55 passed in 7.72 seconds\n")
    assert runner.failing_ids_of(out) == ["libnessus/test/test_b.py::TestB::test_get"]


def test_engine_drops_failing_ids_that_do_not_cover_every_failure(tmp_path, monkeypatch):
    # 2 failures but 1 parsable ID: the list is incomplete, so the verdict is
    # judged on counts (restored) instead of a wrong subset check.
    out = FAILING_OUT.replace("1 failed, 2 passed", "2 failed, 2 passed")
    _patch(monkeypatch, tmp_path, out)
    era = {"collected": 4, "passed": 2, "failed": 2, "errors": 0, "failing_ids": ["x::y"]}
    _, verdict = _verdict(tmp_path, runner._revive_inner("demo", era=era))
    assert verdict["restored_to_era"] is True


def test_failing_ids_unittest_same_id_on_38_and_313():
    # 3.8 prints "(module.Class)", 3.11+ prints "(module.Class.method)".
    old = runner.failing_ids_of(ut_out("tests.test_userid.TestUserId"))
    new = runner.failing_ids_of(ut_out("tests.test_userid.TestUserId.test_login"))
    assert old == new == ["tests.test_userid.TestUserId.test_login"]


def test_failing_ids_ignore_unittest_result_line_and_passing_runs():
    assert "(failures=1)" not in " ".join(runner.failing_ids_of(ut_out("m.C")))
    assert runner.failing_ids_of("3 passed in 0.1s\n===RUNNER===pytest\n") == []


def test_run_meta_carries_failing_ids_only_when_some_fail():
    assert runner.run_meta(PANDEVICE_OUT)["failing_ids"] == [
        "tests/test_userid.py::TestUserId::test_login"]
    assert "failing_ids" not in runner.run_meta("1 passed in 0.1s\n===RUNNER===pytest\n")


def test_sandbox_pytest_always_prints_short_summary():
    # pytest < 6 prints no FAILED/ERROR summary by default; era runs need it.
    assert sandbox.TEST_SCRIPT.count("python -m pytest -q --color=no -rfE") == 2


# ---- reason_error_of ------------------------------------------------------ #

def test_reason_error_uses_pytest_summary_for_assertion_failures():
    assert runner.reason_error_of(PANDEVICE_OUT) == (
        "FAILED tests/test_userid.py::TestUserId::test_login - AssertionError: expecte...")


def test_reason_error_uses_last_pip_error_on_install_failure():
    assert runner.reason_error_of(TF_OUT) == (
        "ERROR: No matching distribution found for tensorflow==2.4.1")


def test_reason_error_prefers_first_error_of():
    out = "E   ModuleNotFoundError: No module named 'six'\n1 error in 0.1s\n"
    assert runner.reason_error_of(out) == runner.first_error_of(out)


def test_reason_error_empty_when_nothing_recognizable():
    assert runner.reason_error_of("segfault?\n===DONE===\n") == ""


# ---- restored_to_era ------------------------------------------------------ #

ERA = {"collected": 416, "passed": 415, "failed": 1, "errors": 0}


def rev(passed, failed, errors, ids=None):
    r = {"after": {"passed": passed, "failed": failed, "errors": errors}}
    if ids is not None:
        r["failing_ids"] = ids
    return r


def test_restored_when_counts_match_era():
    assert restored_to_era(rev(415, 1, 0), ERA)


def test_not_restored_on_new_failure_or_lost_tests():
    assert not restored_to_era(rev(414, 2, 0), ERA)
    assert not restored_to_era(rev(400, 1, 0), ERA)


def test_ids_decide_when_both_sides_have_them():
    era = dict(ERA, failing_ids=["t.py::old"])
    assert restored_to_era(rev(415, 1, 0, ["t.py::old"]), era)
    assert not restored_to_era(rev(415, 1, 0, ["t.py::new"]), era)


# ---- EventWriter ts ------------------------------------------------------- #

def test_event_ts_strictly_increasing_within_one_millisecond(tmp_path, monkeypatch):
    monkeypatch.setattr(events, "_RUNS", tmp_path)
    frozen = datetime(2026, 11, 27, 22, 28, 39, 713400, tzinfo=timezone.utc)

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return frozen

    monkeypatch.setattr(events, "datetime", Frozen)
    w = events.EventWriter("2026-11-27-222801-demo", "demo")
    ts = [w.write("run_started", version="1.0", python="3.13")["ts"] for _ in range(3)]
    assert ts == ["2026-11-27T22:28:39.713Z", "2026-11-27T22:28:39.714Z",
                  "2026-11-27T22:28:39.715Z"]


# ---- engine end to end ---------------------------------------------------- #

FAILING_OUT = ("===RUNNER===pytest\n"
               "=========================== short test summary info ============================\n"
               "FAILED tests/test_demo.py::test_old - AssertionError: nope\n"
               "1 failed, 2 passed in 0.05s\n")


def _patch(monkeypatch, tmp_path, out):
    monkeypatch.setattr(runner, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(events, "_RUNS", tmp_path / "runs")
    monkeypatch.setattr(sandbox, "ensure_base_image", lambda: None)

    def fake_extract_sdist(pkg, work, name):
        root = work / "src" / "demo-1.0" / "tests"
        root.mkdir(parents=True)
        (root.parent / "setup.py").write_text("from setuptools import setup\nsetup()\n",
                                              encoding="utf-8")
        (root / "test_demo.py").write_text("def test_old():\n    assert 0\n",
                                           encoding="utf-8")
        return "1.0"

    monkeypatch.setattr(sandbox, "extract_sdist", fake_extract_sdist)
    monkeypatch.setattr(source, "pypi_info", lambda *a, **k: {"urls": []})
    monkeypatch.setattr(source, "sdist_url", lambda info: None)
    monkeypatch.setattr(sandbox, "run_tests", lambda *a, **k: (1, out))


def _verdict(tmp_path, result):
    path = tmp_path / "runs" / result["run_id"] / "events.jsonl"
    rows = [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines()]
    return rows, rows[-1]


def test_engine_marks_failed_run_restored_to_era(tmp_path, monkeypatch):
    _patch(monkeypatch, tmp_path, FAILING_OUT)
    era = {"collected": 3, "passed": 2, "failed": 1, "errors": 0,
           "failing_ids": ["tests/test_demo.py::test_old"]}
    result = runner._revive_inner("demo", era=era)
    rows, verdict = _verdict(tmp_path, result)
    assert verdict["status"] == "failed"  # status unchanged: a separate tier
    assert verdict["restored_to_era"] is True
    assert "AssertionError" in verdict["reason"]
    base = next(r for r in rows if r["type"] == "baseline")
    assert base["failing_ids"] == ["tests/test_demo.py::test_old"]


def test_engine_omits_restored_to_era_without_era(tmp_path, monkeypatch):
    _patch(monkeypatch, tmp_path, FAILING_OUT)
    _, verdict = _verdict(tmp_path, runner._revive_inner("demo"))
    assert "restored_to_era" not in verdict


def test_engine_not_restored_when_failure_is_new(tmp_path, monkeypatch):
    _patch(monkeypatch, tmp_path, FAILING_OUT)
    era = {"collected": 3, "passed": 3, "failed": 0, "errors": 0, "failing_ids": []}
    _, verdict = _verdict(tmp_path, runner._revive_inner("demo", era=era))
    assert verdict["restored_to_era"] is False


def test_engine_stores_output_tail_when_no_error_line(tmp_path, monkeypatch):
    out = "".join("noise %d\n" % i for i in range(30)) + "1 failed, 2 passed in 0.05s\n"
    _patch(monkeypatch, tmp_path, out)
    _, verdict = _verdict(tmp_path, runner._revive_inner("demo"))
    assert verdict["reason"].startswith("no matching rule")
    assert len(verdict["error_tail"]) == 20
    assert verdict["error_tail"][-1] == "1 failed, 2 passed in 0.05s"


def test_cli_passes_era_json_to_revive(monkeypatch, tmp_path):
    seen = {}

    def fake_revive(pkg, log=None, era=None, **_):
        seen.update(pkg=pkg, era=era)
        return {"run_id": "r", "status": "failed", "reason": "x", "rules_used": [],
                "before": {}, "after": {}}

    monkeypatch.setattr(cli, "revive", fake_revive)
    cli.main(["revive", "demo", "--era", json.dumps(ERA)])
    assert seen == {"pkg": "demo", "era": ERA}
