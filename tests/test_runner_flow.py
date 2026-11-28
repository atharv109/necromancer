"""Runner-flow tests for the r010 test-dependency branch (spec r010 task 11).

These are Docker-free, engine-side unit tests. They exercise the routing logic
the runner uses to reach r010's test-dependency branch, the ctx channel r010
signals through on a test-file owner, the contract-validity of the emitted
`test_dependency` event, and -- by monkeypatching the Docker-backed sandbox and
PyPI calls -- the end-to-end path through `_revive_inner` where a test-file
import of an undeclared dependency is resolved by a TEST-ENVIRONMENT-ONLY
install, the `test_dependency` event is emitted, the frozen test file is left
byte-for-byte unchanged, and the run ends `revived`.

What these tests DO cover (Docker-free):
- first_matching_rule(first_error, owner=<test file>) selects r010 for a mapped
  test-file module (`six`) and does NOT select r010 for a test-file `distutils`
  import (r010 deliberately refuses that; task 9.2).
- r010.apply populates ctx["test_dependencies"] for a test-file owner and writes
  no file (empty changed list).
- A `test_dependency` event carrying module/distribution/rule_id/test_file
  validates against the contract schema through the real EventWriter.
- The runner helper `_missing_module_top_level` reduces a dotted missing module
  to its top-level segment.
- End-to-end through `_revive_inner` with the sandbox + PyPI monkeypatched: the
  routing reaches r010's branch, the drained distribution is passed to the rerun
  via `test_dependencies`, the `test_dependency` event is written with the right
  fields, the test file is unchanged, the verdict is `revived`, AND the
  fall-through case where r010 does NOT claim the error runs the modernizer.

What is LEFT to integration (needs real Docker, not covered here):
- That `sandbox.run_tests(..., test_dependencies=[dist])` actually `pip install`s
  the distribution into the throwaway container and that the real pytest suite
  then imports the module. Here `sandbox.run_tests` is a scripted fake; the
  install side effect is asserted only at the call-argument level (the drained
  distribution list reaches the fake), not by running pip or pytest for real.
"""

from pathlib import Path

import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import engine.runner as runner
import engine.sandbox as sandbox
import engine.source as source
from engine.events import EventWriter
from engine.guard import SourceTree
from engine.rules import RULES, first_matching_rule


def _by_rule_id(rule_id):
    return next(r for r in RULES if r.RULE_ID == rule_id)


R10 = _by_rule_id("MR-2026-010-missing-dependency")

# A real pytest collection failure for a test file importing an undeclared dep.
SIX_ERR = "ModuleNotFoundError: No module named 'six'"
DISTUTILS_ERR = "ModuleNotFoundError: No module named 'distutils'"


def tree(tmp_path, files):
    for rel, text in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return SourceTree(tmp_path)


# --------------------------------------------------------------------------- #
# (a) routing: first_matching_rule with a test-file owner selects r010 for a
#     mapped module and NOT for a test-file distutils import.
# --------------------------------------------------------------------------- #

def test_first_matching_rule_selects_r010_for_mapped_test_file_module():
    rule = first_matching_rule(SIX_ERR, "tests/test_thing.py")
    assert rule is not None
    assert rule.RULE_ID == "MR-2026-010-missing-dependency"


def test_first_matching_rule_does_not_select_r010_for_distutils_in_test_file():
    # r010 deliberately refuses the distutils entry for a test-file owner (task
    # 9.2), so it must NOT be the rule returned for distutils-in-test.
    rule = first_matching_rule(DISTUTILS_ERR, "tests/test_thing.py")
    assert rule is None or rule.RULE_ID != "MR-2026-010-missing-dependency"


def test_r010_matches_mapped_module_ignores_test_owner():
    # Membership alone decides the non-distutils entries; owner is ignored.
    assert R10.matches(SIX_ERR, "tests/test_thing.py") is True
    assert R10.matches(SIX_ERR, None) is True


def test_r010_refuses_distutils_for_test_owner_but_claims_source():
    assert R10.matches(DISTUTILS_ERR, "tests/test_x.py") is False
    assert R10.matches(DISTUTILS_ERR, "src/pkg/mod.py") is True


# --------------------------------------------------------------------------- #
# (b) r010.apply populates ctx["test_dependencies"] for a test-file owner and
#     writes no file.
# --------------------------------------------------------------------------- #

def test_r010_apply_populates_test_dependencies_for_test_owner(tmp_path):
    t = tree(tmp_path, {
        "setup.py": "from setuptools import setup\nsetup(name='x')\n",
        "tests/test_thing.py": "import six\n\n\ndef test_ok():\n    assert six\n",
    })
    before = t.checksums()
    ctx = {"first_error": SIX_ERR, "owner_file": "tests/test_thing.py",
           "test_dependencies": []}
    changed = R10.apply(t, ctx)
    # No package file edited; the signal is carried purely by the ctx channel.
    assert changed == []
    assert ctx["test_dependencies"] == ["six"]
    # Every file byte-for-byte unchanged (test file especially).
    assert t.checksums() == before


def test_r010_apply_maps_import_name_to_differing_distribution(tmp_path):
    # yaml -> PyYAML: apply must record the distribution value, not the key.
    t = tree(tmp_path, {
        "tests/test_cfg.py": "import yaml\n\n\ndef test_ok():\n    assert yaml\n",
    })
    ctx = {"first_error": "ModuleNotFoundError: No module named 'yaml'",
           "owner_file": "tests/test_cfg.py", "test_dependencies": []}
    changed = R10.apply(t, ctx)
    assert changed == []
    assert ctx["test_dependencies"] == ["PyYAML"]


# --------------------------------------------------------------------------- #
# (c) the test_dependency event validates against the contract via EventWriter.
# --------------------------------------------------------------------------- #

def test_test_dependency_event_validates_against_contract(tmp_path, monkeypatch):
    # Point the runs dir at tmp so EventWriter writes nothing permanent.
    import engine.events as events
    monkeypatch.setattr(events, "_RUNS", tmp_path)
    w = EventWriter("2026-01-01-000000-demo", "demo")
    w.write("run_started", version="1.0", python="3.13")
    ev = w.write("test_dependency", module="six", distribution="six",
                 rule_id="MR-2026-010-missing-dependency",
                 test_file="tests/test_thing.py")
    assert ev["type"] == "test_dependency"
    assert ev["module"] == "six"
    assert ev["distribution"] == "six"
    assert ev["rule_id"] == "MR-2026-010-missing-dependency"
    assert ev["test_file"] == "tests/test_thing.py"
    # seq increments, ts present.
    assert ev["seq"] == 1


def test_test_dependency_event_with_differing_distribution(tmp_path, monkeypatch):
    import engine.events as events
    monkeypatch.setattr(events, "_RUNS", tmp_path)
    w = EventWriter("2026-01-01-000001-demo", "demo")
    ev = w.write("test_dependency", module="yaml", distribution="PyYAML",
                 rule_id="MR-2026-010-missing-dependency",
                 test_file="tests/test_cfg.py")
    assert ev["distribution"] == "PyYAML"
    assert ev["module"] == "yaml"


# --------------------------------------------------------------------------- #
# (d) the runner helper that derives the module field.
# --------------------------------------------------------------------------- #

def test_missing_module_top_level():
    assert runner._missing_module_top_level(SIX_ERR) == "six"
    assert runner._missing_module_top_level(
        "No module named 'dateutil.parser'") == "dateutil"
    assert runner._missing_module_top_level("invalid mode: 'U'") is None
    assert runner._missing_module_top_level("") is None
    assert runner._missing_module_top_level(None) is None


@pytest.mark.parametrize(("path", "expected"), [
    ("requirements.txt", "requirements.txt"),
    ("./requirements.txt", "requirements.txt"),
    ("/work/src/x-1.0/VERSION", "VERSION"),
])
def test_missing_file_relpath_normalizes_sdist_paths(path, expected):
    out = f"FileNotFoundError: [Errno 2] No such file or directory: '{path}'"
    assert runner._missing_file_relpath(out) == expected


# --------------------------------------------------------------------------- #
# (e) end-to-end through _revive_inner with sandbox + PyPI monkeypatched.
# --------------------------------------------------------------------------- #

def _install_fake_sdist(work, test_body):
    """Create a fake unpacked sdist under work/src/<root>/ for the runner."""
    root = work / "src" / "demo-1.0"
    (root / "tests").mkdir(parents=True, exist_ok=True)
    (root / "setup.py").write_text(
        "from setuptools import setup\nsetup(name='demo', version='1.0')\n",
        encoding="utf-8")
    (root / "demo.py").write_text("VALUE = 1\n", encoding="utf-8")
    (root / "tests" / "test_demo.py").write_text(test_body, encoding="utf-8")
    return root


def _patch_sandbox_and_source(monkeypatch, tmp_path, run_tests_fn, test_body):
    """Patch the Docker-backed + network calls _revive_inner makes."""
    # Redirect the runs dir to tmp so nothing permanent is written.
    monkeypatch.setattr(runner, "RUNS_DIR", tmp_path / "runs")
    import engine.events as events
    monkeypatch.setattr(events, "_RUNS", tmp_path / "runs")

    monkeypatch.setattr(sandbox, "ensure_base_image", lambda: None)

    def fake_extract_sdist(pkg, work, name):
        _install_fake_sdist(work, test_body)
        return "1.0"

    monkeypatch.setattr(sandbox, "extract_sdist", fake_extract_sdist)
    monkeypatch.setattr(source, "pypi_info", lambda *a, **k: {"urls": []})
    monkeypatch.setattr(source, "sdist_url", lambda info: None)
    monkeypatch.setattr(sandbox, "run_tests", run_tests_fn)


SIX_TEST_BODY = (
    "import six\n\n\n"
    "def test_uses_six():\n"
    "    assert six.PY3\n"
)


def test_revive_inner_reaches_r010_test_dependency_branch(tmp_path, monkeypatch):
    """Baseline fails with `No module named 'six'` in the test file; r010 is
    selected, apply requests the test-env install, the rerun (with the drained
    distribution) passes, the `test_dependency` event is emitted, the test file
    is unchanged, and the verdict is revived."""
    calls = []

    # Baseline: collection error importing six (undeclared test dep).
    baseline_out = (
        "===RUNNER===pytest\n"
        'tests/test_demo.py:1: in <module>\n'
        "    import six\n"
        "E   ModuleNotFoundError: No module named 'six'\n"
        "ERROR collecting tests/test_demo.py\n"
        "1 error in 0.10s\n"
    )
    # Rerun after six is installed into the test env: the suite passes.
    passing_out = (
        "===RUNNER===pytest\n"
        "tests/test_demo.py .\n"
        "1 passed in 0.05s\n"
    )

    def fake_run_tests(work, name, timeout_s=None, test_dependencies=None):
        calls.append({"name": name,
                      "test_dependencies": list(test_dependencies or [])})
        # First call is the baseline (no deps yet); later calls have six.
        if "six" in (test_dependencies or []):
            return 0, passing_out
        return 1, baseline_out

    _patch_sandbox_and_source(monkeypatch, tmp_path, fake_run_tests, SIX_TEST_BODY)

    result = runner._revive_inner("demo")

    assert result["status"] == "revived", result
    # The rerun that passed must have received the drained distribution.
    assert any(c["test_dependencies"] == ["six"] for c in calls), calls

    # The test_dependency event was emitted with the expected fields.
    run_id = result["run_id"]
    events_path = tmp_path / "runs" / run_id / "events.jsonl"
    import json
    rows = [json.loads(ln) for ln in events_path.read_text(
        encoding="utf-8").splitlines() if ln.strip()]
    td = [r for r in rows if r["type"] == "test_dependency"]
    assert len(td) == 1, rows
    assert td[0]["module"] == "six"
    assert td[0]["distribution"] == "six"
    assert td[0]["rule_id"] == "MR-2026-010-missing-dependency"
    assert td[0]["test_file"].endswith("test_demo.py")
    # r010's test-only install is an applied rule: the tier is brought back
    assert rows[-1]["type"] == "verdict" and rows[-1]["tier"] == "revived"

    # The frozen test file was never edited.
    test_file = tmp_path / "runs" / run_id / "work" / "src" / "demo-1.0" / "tests" / "test_demo.py"
    assert test_file.read_text(encoding="utf-8") == SIX_TEST_BODY


def test_revived_run_whose_baseline_matched_the_era_is_alive_not_revived(tmp_path, monkeypatch):
    """Same run, but the era run on 3.8 had the same single collection error as
    the 3.13 baseline: the baseline already matched the era, so nothing was
    brought back. Status stays revived; the tier is alive (matches era)."""
    baseline_out = ("===RUNNER===pytest\n"
                    "E   ModuleNotFoundError: No module named 'six'\n"
                    "ERROR collecting tests/test_demo.py\n1 error in 0.10s\n")
    passing_out = "===RUNNER===pytest\ntests/test_demo.py .\n1 passed in 0.05s\n"

    def fake_run_tests(work, name, timeout_s=None, test_dependencies=None):
        return (0, passing_out) if "six" in (test_dependencies or []) else (1, baseline_out)

    _patch_sandbox_and_source(monkeypatch, tmp_path, fake_run_tests, SIX_TEST_BODY)
    era = {"collected": 1, "passed": 0, "failed": 0, "errors": 1}
    result = runner._revive_inner("demo", era=era)
    import json
    rows = [json.loads(ln) for ln in (tmp_path / "runs" / result["run_id"] / "events.jsonl")
            .read_text(encoding="utf-8").splitlines() if ln.strip()]
    verdict = rows[-1]
    assert verdict["status"] == "revived"
    assert verdict["tier"] == "alive (matches era)"


def test_revive_inner_installs_several_test_dependencies(tmp_path, monkeypatch):
    """Fix 2: a run missing SEVERAL undeclared test-only dependencies (the talon
    pynose->mock case) installs them one after another. Baseline misses `nose`
    (maps to pynose); after that install the suite misses `mock` in the test
    file; after mock the suite passes. Two test_dependency events are emitted and
    the verdict is revived."""
    body = (
        "import nose\nimport mock\n\n\n"
        "def test_ok():\n    assert True\n"
    )

    def collect_err(mod):
        return (
            "===RUNNER===pytest\n"
            f"tests/test_demo.py:1: in <module>\n    import {mod}\n"
            f"E   ModuleNotFoundError: No module named '{mod}'\n"
            f"ERROR collecting tests/test_demo.py\n1 error in 0.1s\n"
        )

    passing_out = ("===RUNNER===pytest\ntests/test_demo.py .\n1 passed in 0.05s\n")

    def fake_run_tests(work, name, timeout_s=None, test_dependencies=None):
        deps = list(test_dependencies or [])
        if "pynose" in deps and "mock" in deps:
            return 0, passing_out
        if "pynose" in deps:          # nose satisfied, mock still missing
            return 1, collect_err("mock")
        return 1, collect_err("nose")  # baseline: nose missing first

    _patch_sandbox_and_source(monkeypatch, tmp_path, fake_run_tests, body)

    result = runner._revive_inner("demo")
    assert result["status"] == "revived", result

    run_id = result["run_id"]
    import json
    rows = [json.loads(ln) for ln in (
        tmp_path / "runs" / run_id / "events.jsonl").read_text(
        encoding="utf-8").splitlines() if ln.strip()]
    td = [r for r in rows if r["type"] == "test_dependency"]
    assert [(r["module"], r["distribution"]) for r in td] == [
        ("nose", "pynose"), ("mock", "mock")], td


def test_revive_inner_test_dep_uncovers_source_error_returns_to_rule_loop(
        tmp_path, monkeypatch):
    """Fix 3: after a test-env install, the next error lives in PACKAGE SOURCE
    (street-address: installing a test dep uncovers `six` missing in
    streetaddress/streetaddress.py). That is not Blocked_By_Test, so the runner
    returns to the normal rule loop; r010's source path adds `six` to
    install_requires, and after that the suite passes -> revived with a
    rule_applied event (not a blocked verdict)."""
    body = (
        "import mock\n\n\n"
        "def test_ok():\n    assert True\n"
    )

    test_collect_err = (
        "===RUNNER===pytest\n"
        "tests/test_demo.py:1: in <module>\n    import mock\n"
        "E   ModuleNotFoundError: No module named 'mock'\n"
        "ERROR collecting tests/test_demo.py\n1 error in 0.1s\n"
    )
    # After mock is installed, collection reaches the package source import,
    # which fails on undeclared `six` inside demo.py (package source, not a test).
    source_collect_err = (
        "===RUNNER===pytest\n"
        "demo.py:1: in <module>\n    import six\n"
        "E   ModuleNotFoundError: No module named 'six'\n"
        "ERROR collecting tests/test_demo.py\n1 error in 0.1s\n"
    )
    passing_out = ("===RUNNER===pytest\ntests/test_demo.py .\n1 passed in 0.05s\n")

    def fake_run_tests(work, name, timeout_s=None, test_dependencies=None):
        deps = list(test_dependencies or [])
        # The source rule edits setup.py (install_requires=["six"]); detect that
        # edit to decide the suite now passes (mirrors `six` being installed as a
        # declared runtime dependency in the real build).
        setup_txt = (work / "src" / "demo-1.0" / "setup.py").read_text(
            encoding="utf-8")
        if '"six"' in setup_txt or "'six'" in setup_txt:
            return 0, passing_out
        if "mock" in deps:
            return 1, source_collect_err   # mock satisfied, source six missing
        return 1, test_collect_err          # baseline: test-file mock missing

    _patch_sandbox_and_source(monkeypatch, tmp_path, fake_run_tests, body)

    result = runner._revive_inner("demo")
    assert result["status"] == "revived", result

    run_id = result["run_id"]
    import json
    rows = [json.loads(ln) for ln in (
        tmp_path / "runs" / run_id / "events.jsonl").read_text(
        encoding="utf-8").splitlines() if ln.strip()]
    # The test-only dep (mock) was installed into the test env ...
    td = [r for r in rows if r["type"] == "test_dependency"]
    assert [(r["module"], r["distribution"]) for r in td] == [("mock", "mock")], td
    # ... and the source `six` error was cleared by a source rule in the main
    # loop (rule_applied), NOT a blocked verdict.
    applied = [r for r in rows if r["type"] == "rule_applied"]
    assert applied, rows
    assert applied[-1]["rule_id"] == "MR-2026-010-missing-dependency"
    verdict = [r for r in rows if r["type"] == "verdict"][-1]
    assert verdict["status"] == "revived", verdict


def test_revive_inner_falls_through_to_modernizer_when_r010_declines(
        tmp_path, monkeypatch):
    """A test-file break that r010 does NOT claim (an unmapped module) must not
    emit a test_dependency event; the modernizer path runs instead and, with no
    transform applicable, the run ends blocked. This guards that the r010 branch
    is scoped to claimed errors only and leaves the existing modernizer path
    intact as the else/fall-through."""
    unmapped_body = (
        "import numpy\n\n\n"
        "def test_uses_numpy():\n"
        "    assert numpy\n"
    )
    baseline_out = (
        "===RUNNER===pytest\n"
        'tests/test_demo.py:1: in <module>\n'
        "    import numpy\n"
        "E   ModuleNotFoundError: No module named 'numpy'\n"
        "ERROR collecting tests/test_demo.py\n"
        "1 error in 0.10s\n"
    )

    def fake_run_tests(work, name, timeout_s=None, test_dependencies=None):
        # numpy is unmapped; r010 never claims it, so no test-env install is ever
        # requested and every run reports the same collection error.
        return 1, baseline_out

    _patch_sandbox_and_source(monkeypatch, tmp_path, fake_run_tests, unmapped_body)

    result = runner._revive_inner("demo")

    # numpy is not in MODULE_TO_DIST, so r010 declines; the modernizer has no
    # applicable transform for a bare unmapped import -> blocked.
    assert result["status"] == "blocked", result

    run_id = result["run_id"]
    events_path = tmp_path / "runs" / run_id / "events.jsonl"
    import json
    rows = [json.loads(ln) for ln in events_path.read_text(
        encoding="utf-8").splitlines() if ln.strip()]
    assert not [r for r in rows if r["type"] == "test_dependency"], rows


# --------------------------------------------------------------------------- #
# pytest import-mode retry: the sandbox marker becomes runner_flags.
# --------------------------------------------------------------------------- #

def test_runner_flags_parsed_from_sandbox_marker():
    out = ("1 passed in 0.1s\n===PYTEST_FLAGS===--import-mode=importlib\n"
           "===RUNNER===pytest\n")
    assert runner.runner_flags_of(out) == ["--import-mode=importlib"]
    assert runner.run_meta(out) == {
        "runner": "pytest", "runner_flags": ["--import-mode=importlib"]}


def test_run_meta_omits_runner_flags_without_retry():
    assert runner.run_meta("1 passed in 0.1s\n===RUNNER===pytest\n") == {
        "runner": "pytest"}


def test_sandbox_script_retries_import_file_mismatch_once_with_importlib():
    script = sandbox.TEST_SCRIPT
    assert 'grep -q "import file mismatch"' in script
    assert script.count("--import-mode=importlib") == 2  # the rerun + its marker


def test_tests_run_and_baseline_with_runner_flags_validate(tmp_path, monkeypatch):
    import engine.events as events
    monkeypatch.setattr(events, "_RUNS", tmp_path)
    w = EventWriter("2026-01-01-000002-demo", "demo")
    meta = runner.run_meta("===PYTEST_FLAGS===--import-mode=importlib\n")
    w.write("baseline", install_ok=True, collected=1, passed=1, failed=0,
            errors=0, first_error="", **meta)
    ev = w.write("tests_run", collected=1, passed=1, failed=0, errors=0,
                 duration_s=0.1, output_tail=["1 passed"], **meta)
    assert ev["runner_flags"] == ["--import-mode=importlib"]


def test_revive_inner_stops_when_installed_dependency_does_not_clear_import(
        tmp_path, monkeypatch):
    """The installed distribution does not provide the import (the error is the
    same `No module named 'six'` after installing six). The loop must stop
    instead of reinstalling the same distribution forever."""
    stuck_out = (
        "===RUNNER===pytest\n"
        'tests/test_demo.py:1: in <module>\n'
        "    import six\n"
        "E   ModuleNotFoundError: No module named 'six'\n"
        "ERROR collecting tests/test_demo.py\n"
        "1 error in 0.10s\n"
    )
    calls = []

    def fake_run_tests(work, name, timeout_s=None, test_dependencies=None):
        calls.append(list(test_dependencies or []))
        if len(calls) > 6:
            raise AssertionError(f"test-dependency loop did not stop: {calls}")
        return 1, stuck_out

    _patch_sandbox_and_source(monkeypatch, tmp_path, fake_run_tests, SIX_TEST_BODY)
    monkeypatch.setattr(runner.modernize, "try_modernize",
                        lambda tree, ctx: runner.modernize.ModernizeResult(
                            accepted=False, transforms_applied=[],
                            reason="byte_identity", checks=None))

    result = runner._revive_inner("demo")

    assert result["status"] in ("blocked", "failed"), result
    assert calls.count(["six"]) == 1, calls  # installed once, never repeated


# --------------------------------------------------------------------------- #
# (f) git fallback: an sdist with no tests is swapped for the tagged repo.
# --------------------------------------------------------------------------- #

def test_revive_inner_git_fallback_clones_tagged_source(tmp_path, monkeypatch):
    """The sdist ships no tests, so the runner resolves a release tag, CLONES
    it, swaps /work/src and re-baselines on the clone. Regression: 5b20fe2
    dropped the clone call, so the "git" re-baseline silently re-ran the
    sdist and every such package ended "no tests in source (git <ref>)"."""
    clones = []

    def fake_extract_sdist(pkg, work, name):
        root = work / "src" / "demo-1.0"
        root.mkdir(parents=True)
        (root / "setup.py").write_text("from setuptools import setup\nsetup()\n",
                                       encoding="utf-8")
        return "1.0"

    def fake_clone(image, work, name, repo_url, ref):
        # Mirror CLONE_SCRIPT: the checkout lands at sandbox.GIT_CHECKOUT.
        root = work / "src_git" / sandbox.GIT_CHECKOUT
        (root / ".git").mkdir(parents=True)
        (root / "test").mkdir()
        (root / "setup.py").write_text("from setuptools import setup\nsetup()\n",
                                       encoding="utf-8")
        (root / "test" / "test_demo.py").write_text("def test_ok():\n    pass\n",
                                                   encoding="utf-8")
        clones.append((repo_url, ref))

    def fake_run_tests(work, name, timeout_s=None, test_dependencies=None):
        # TEST_SCRIPT runs in the first directory under /work/src.
        sd = sorted(p for p in (work / "src").iterdir() if p.is_dir())[0]
        if (sd / "test" / "test_demo.py").exists():
            return 0, "===RUNNER===pytest\ntest/test_demo.py .\n1 passed in 0.01s\n"
        return 5, "===RUNNER===pytest\nno tests ran in 0.01s\n"

    _patch_sandbox_and_source(monkeypatch, tmp_path, fake_run_tests, "")
    monkeypatch.setattr(sandbox, "extract_sdist", fake_extract_sdist)
    monkeypatch.setattr(source, "resolve_git_source",
                        lambda *a, **k: {"url": "https://github.com/o/demo", "ref": "v1.0"})
    monkeypatch.setattr(sandbox, "clone_tagged_source", fake_clone)

    result = runner._revive_inner("demo")

    assert clones == [("https://github.com/o/demo", "v1.0")]
    assert result["status"] == "already_works", result


def test_revive_inner_git_fallback_judges_the_clone_output(tmp_path, monkeypatch):
    """After the git swap the rule loop must read the clone's test output, not
    the sdist's empty one: the clone's error (in a test file) blocks the run."""
    def fake_extract_sdist(pkg, work, name):
        root = work / "src" / "demo-1.0"
        root.mkdir(parents=True)
        (root / "setup.py").write_text("from setuptools import setup\nsetup()\n",
                                       encoding="utf-8")
        return "1.0"

    def fake_clone(image, work, name, repo_url, ref):
        root = work / "src_git" / sandbox.GIT_CHECKOUT
        (root / "test").mkdir(parents=True)
        (root / "setup.py").write_text("from setuptools import setup\nsetup()\n",
                                       encoding="utf-8")
        (root / "test" / "test_demo.py").write_text("import numpy as np\nX = np.float\n",
                                                   encoding="utf-8")

    git_out = ("===RUNNER===pytest\n"
               "test/test_demo.py:2: in <module>\n"
               "    X = np.float\n"
               "E   AttributeError: module 'numpy' has no attribute 'float'\n"
               "1 error in 0.05s\n")

    def fake_run_tests(work, name, timeout_s=None, test_dependencies=None):
        sd = sorted(p for p in (work / "src").iterdir() if p.is_dir())[0]
        if (sd / "test").exists():
            return 2, git_out
        return 5, "===RUNNER===pytest\nno tests ran in 0.01s\n"

    _patch_sandbox_and_source(monkeypatch, tmp_path, fake_run_tests, "")
    monkeypatch.setattr(sandbox, "extract_sdist", fake_extract_sdist)
    monkeypatch.setattr(source, "resolve_git_source",
                        lambda *a, **k: {"url": "https://github.com/o/demo", "ref": "v1.0"})
    monkeypatch.setattr(sandbox, "clone_tagged_source", fake_clone)
    monkeypatch.setattr(runner.modernize, "try_modernize",
                        lambda tree, ctx: runner.modernize.ModernizeResult(
                            accepted=False, transforms_applied=[],
                            reason="byte_identity", checks=None))

    result = runner._revive_inner("demo")

    assert result["status"] == "blocked", result
    assert "test/test_demo.py" in result["reason"]


@pytest.mark.parametrize("tag_has_file", [True, False])
def test_revive_inner_missing_sdist_file_switches_only_when_tag_has_it(
        tmp_path, monkeypatch, tag_has_file):
    clones = []
    calls = []

    def fake_clone(image, work, name, repo_url, ref):
        root = work / "src_git" / sandbox.GIT_CHECKOUT
        (root / "tests").mkdir(parents=True)
        (root / "setup.py").write_text("from setuptools import setup\nsetup()\n",
                                        encoding="utf-8")
        (root / "tests" / "test_demo.py").write_text(
            "def test_ok():\n    pass\n", encoding="utf-8")
        if tag_has_file:
            (root / "requirements.txt").write_text("", encoding="utf-8")
        clones.append((repo_url, ref))

    def fake_run_tests(work, name, timeout_s=None, test_dependencies=None):
        calls.append(name)
        root = next(p for p in (work / "src").iterdir() if p.is_dir())
        if (root / "requirements.txt").exists():
            return 0, "===RUNNER===pytest\n1 passed in 0.01s\n"
        return 32, ("FileNotFoundError: [Errno 2] No such file or directory: "
                    "'requirements.txt'\n")

    _patch_sandbox_and_source(monkeypatch, tmp_path, fake_run_tests, SIX_TEST_BODY)
    monkeypatch.setattr(source, "resolve_git_source",
                        lambda *a, **k: {"url": "https://github.com/o/demo", "ref": "v1.0"})
    monkeypatch.setattr(sandbox, "clone_tagged_source", fake_clone)

    result = runner._revive_inner("demo")

    assert clones == [("https://github.com/o/demo", "v1.0")]
    import json
    rows = [json.loads(line) for line in (
        tmp_path / "runs" / result["run_id"] / "events.jsonl"
    ).read_text(encoding="utf-8").splitlines()]
    starts = [row for row in rows if row["type"] == "run_started"]
    if tag_has_file:
        assert len(starts) == 2
        assert starts[1]["source"] == {
            "kind": "git", "url": "https://github.com/o/demo", "ref": "v1.0",
            "note": "sdist missing requirements.txt; present at tag v1.0"}
        assert len([row for row in rows if row["type"] == "baseline"]) == 2
        assert result["status"] == "already_works"
    else:
        assert len(starts) == 1
        assert len(calls) == 1
        assert not (tmp_path / "runs" / result["run_id"] / "work" / "src_git").exists()


def test_revive_inner_missing_sdist_file_without_tag_does_not_switch(
        tmp_path, monkeypatch):
    def fake_run_tests(work, name, timeout_s=None, test_dependencies=None):
        return 32, ("FileNotFoundError: [Errno 2] No such file or directory: "
                    "'requirements.txt'\n")

    _patch_sandbox_and_source(monkeypatch, tmp_path, fake_run_tests, SIX_TEST_BODY)
    monkeypatch.setattr(source, "resolve_git_source",
                        lambda *a, **k: (_ for _ in ()).throw(sandbox.SandboxError("no tag")))
    monkeypatch.setattr(sandbox, "clone_tagged_source",
                        lambda *a, **k: pytest.fail("must not clone without a tag"))

    result = runner._revive_inner("demo")

    import json
    rows = [json.loads(line) for line in (
        tmp_path / "runs" / result["run_id"] / "events.jsonl"
    ).read_text(encoding="utf-8").splitlines()]
    assert len([row for row in rows if row["type"] == "run_started"]) == 1


def test_revive_inner_file_present_in_sdist_does_not_resolve_git(
        tmp_path, monkeypatch):
    def fake_extract(pkg, work, name):
        root = _install_fake_sdist(work, SIX_TEST_BODY)
        (root / "requirements.txt").write_text("", encoding="utf-8")
        return "1.0"

    def fake_run_tests(work, name, timeout_s=None, test_dependencies=None):
        return 32, ("FileNotFoundError: [Errno 2] No such file or directory: "
                    "'requirements.txt'\n")

    _patch_sandbox_and_source(monkeypatch, tmp_path, fake_run_tests, SIX_TEST_BODY)
    monkeypatch.setattr(sandbox, "extract_sdist", fake_extract)
    monkeypatch.setattr(source, "resolve_git_source",
                        lambda *a, **k: pytest.fail("present sdist file must not resolve git"))

    result = runner._revive_inner("demo")
    assert result["status"] in ("failed", "blocked")
