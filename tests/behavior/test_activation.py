"""Activation tests: c001 engages only when there is no runnable test suite.

ACTIVATION (c001 task 12.2, Req 11.1/11.2/11.3): run_behavior_match is invoked
exactly in the runner's no-runnable-suite branch (after the git restart has been
tried) and NOT when a runnable suite exists; a test-suite verdict is never
replaced by a behavior verdict. Docker-free: the sandbox and source calls are
monkeypatched, and run_behavior_match is replaced by a spy.
"""
from __future__ import annotations

import json

import engine.runner as runner
import engine.sandbox as sandbox
import engine.source as source


def _patch_common(monkeypatch, tmp_path, run_tests_fn, files):
    monkeypatch.setattr(runner, "RUNS_DIR", tmp_path / "runs")
    import engine.events as events
    monkeypatch.setattr(events, "_RUNS", tmp_path / "runs")
    monkeypatch.setattr(sandbox, "ensure_base_image", lambda: None)

    def fake_extract(pkg, work, name):
        root = work / "src" / "demo-1.0"
        root.mkdir(parents=True, exist_ok=True)
        for rel, text in files.items():
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
        return "1.0"

    monkeypatch.setattr(sandbox, "extract_sdist", fake_extract)
    monkeypatch.setattr(source, "pypi_info", lambda *a, **k: {"urls": []})
    monkeypatch.setattr(source, "sdist_url", lambda info: None)
    monkeypatch.setattr(sandbox, "run_tests", run_tests_fn)
    # No git tag available: the git restart is tried and fails over to c001.
    monkeypatch.setattr(
        source, "resolve_git_source",
        lambda *a, **k: (_ for _ in ()).throw(sandbox.SandboxError("no tagged source")))
    monkeypatch.setattr(source, "github_repo_urls", lambda info: [])
    monkeypatch.setattr(source, "sdist_before_date", lambda info: None)


def test_c001_engages_in_no_suite_branch(tmp_path, monkeypatch):
    spy = {"called": False, "apply_rules_type": None}

    def fake_behavior(package, tree, ctx, w, run_id, pkg_info, apply_rules):
        spy["called"] = True
        spy["apply_rules_callable"] = callable(apply_rules)
        w.write("verdict", status="revived",
                reason="all 10 kept public-API calls behave as recorded",
                before={"passed": 0, "failed": 0, "errors": 0},
                after={"passed": 10, "failed": 0, "errors": 0},
                behavior_matched=True,
                behavior_calls_kept=10, behavior_calls_matched=10, behavior_calls_dropped=0)
        return {"status": "revived",
                "report_status": "revived (behavior-matched)",
                "reason": "behavior matched"}

    monkeypatch.setattr("engine.behavior.run_behavior_match", fake_behavior)

    # The sdist has NO tests: pytest collects nothing (exit 5).
    def run_tests(work, name, timeout_s=None, test_dependencies=None):
        return 5, "===RUNNER===pytest\nno tests ran in 0.01s\n"

    _patch_common(monkeypatch, tmp_path, run_tests,
                  {"setup.py": "from setuptools import setup\nsetup()\n",
                   "demo.py": "VALUE = 1\n"})

    result = runner._revive_inner("demo")
    assert spy["called"] is True
    assert spy["apply_rules_callable"] is True
    assert result["status"] == "revived"
    assert result["report_status"] == "revived (behavior-matched)"


def test_c001_not_engaged_when_runnable_suite_exists(tmp_path, monkeypatch):
    spy = {"called": False}

    def fake_behavior(*a, **k):
        spy["called"] = True
        raise AssertionError("c001 must not run when a suite exists")

    monkeypatch.setattr("engine.behavior.run_behavior_match", fake_behavior)

    # A real passing suite: c001 is never reached; the test-suite verdict stands.
    def run_tests(work, name, timeout_s=None, test_dependencies=None):
        return 0, "===RUNNER===pytest\ntests/test_demo.py .\n1 passed in 0.01s\n"

    _patch_common(monkeypatch, tmp_path, run_tests,
                  {"setup.py": "from setuptools import setup\nsetup()\n",
                   "demo.py": "VALUE = 1\n",
                   "tests/test_demo.py": "def test_ok():\n    assert True\n"})

    result = runner._revive_inner("demo")
    assert spy["called"] is False
    # The verdict is the test-suite verdict (already_works at baseline here),
    # never a behavior verdict.
    assert result["status"] == "already_works"
    assert "report_status" not in result or \
        result.get("report_status") != "revived (behavior-matched)"
