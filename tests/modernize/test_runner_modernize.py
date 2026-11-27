"""Activation + verdict example tests for the Test Modernizer tier wiring.

Scope (task 10.2 of .kiro/specs/t001-test-modernizer/): the runner-side wiring
that sits between the ``Blocked_By_Test`` condition and the ``blocked`` verdict,
plus the shape of the modernized verdict payload. Two concerns are covered:

ACTIVATION (Req 1.1, 1.2, 1.3)
    The runner invokes ``modernize.try_modernize`` **exactly** in the
    ``Blocked_By_Test`` condition — the first unresolved error's owner is a test
    file and no source-only rule can reach it. When the owner is a non-test
    source file, the runner must defer to the source-only rules and never call
    the modernizer against the test set.

EXAMPLE / VERDICT (Req 10.1, 10.2, 10.3, 12.4)
    When the modernizer accepts a modernization and the re-run suite passes, the
    returned result carries ``tests_modernized=True``, records the
    ``modernize_transforms`` list, and reports status "revived (tests
    modernized)". A verdict event payload carrying those additive fields must
    validate against the LOCAL schema copy under ``fixtures/``, and an invalid
    one (bad transform name / wrong ``tests_modernized`` type) must be rejected.
    A legacy verdict WITHOUT the new fields must still validate (additive).

Docker avoidance
----------------
The runner shells into ``python:3.13-slim`` for sdist extraction and every test
run. These tests NEVER touch Docker: a ``_stub_sandbox`` fixture replaces
``engine.sandbox``'s container helpers with host-only fakes that build a small
package tree on disk and return scripted ``(exit_code, output)`` pairs, and the
PyPI metadata fetch is stubbed too. ``modernize.try_modernize`` is monkeypatched
per scenario to simulate acceptance / rejection and to record whether — and with
what — the runner called it, so the runner's branch behaviour is asserted
without running any real transform or container.

These tests only read/patch engine seams; they never edit engine code.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

import engine.events as events
import engine.runner as runner
import engine.sandbox as sandbox
import engine.source as source
from engine import modernize
from engine.modernize import ModernizeResult
from engine.modernize.verifier import VerifierResult


# ---------------------------------------------------------------------------
# Local schema copy (fixtures/run-event.local.schema.json)
# ---------------------------------------------------------------------------
_SCHEMA_PATH = Path(__file__).parent / "fixtures" / "run-event.local.schema.json"
_LOCAL_SCHEMA = json.loads(_SCHEMA_PATH.read_text(encoding="utf-8"))
_LOCAL_VALIDATOR = Draft202012Validator(_LOCAL_SCHEMA)


def _validates(event: dict) -> bool:
    """True iff ``event`` satisfies the LOCAL schema copy."""
    return not list(_LOCAL_VALIDATOR.iter_errors(event))


def _verdict_event(**overrides) -> dict:
    """A minimal, otherwise-valid verdict event; overrides merge on top."""
    base = {
        "ts": "2026-11-26T00:00:00.000Z",
        "run_id": "2026-11-26-000000-pkg",
        "seq": 7,
        "pkg": "pkg",
        "type": "verdict",
        "status": "revived",
        "reason": "all original tests pass on Python 3.13 after modernization",
        "before": {"passed": 0, "failed": 1, "errors": 0},
        "after": {"passed": 3, "failed": 0, "errors": 0},
    }
    base.update(overrides)
    return base


# ---------------------------------------------------------------------------
# Scripted test-run outputs the runner's parsers key off.
# ---------------------------------------------------------------------------
# A baseline whose first unresolved error lives INSIDE a test file. The runner's
# owner_file_of() walks back from the error line to the nearest
# "<file>.py:<n>: in <module>" frame; that frame names a test path, so
# is_test_path() is true and the Blocked_By_Test branch fires.
_BASELINE_TEST_OWNED = "\n".join(
    [
        "============================= test session starts ==============================",
        "collected 1 item / 1 error",
        "==================================== ERRORS ====================================",
        "_____________________ ERROR collecting tests/test_mod.py _______________________",
        "tests/test_mod.py:3: in <module>",
        "    from flask.ext.cache import Cache",
        "ModuleNotFoundError: No module named 'flask.ext'",
        "=========================== short test summary info ============================",
        "ERROR tests/test_mod.py",
        "1 failed, 0 passed in 0.12s",
    ]
)

# A baseline whose first error lives in a NON-test source file, with a
# source-rule-matchable error (imp -> importlib is r001's trigger). The runner
# must defer to the source-only rules and never call the modernizer.
_BASELINE_SOURCE_OWNED = "\n".join(
    [
        "============================= test session starts ==============================",
        "collected 1 item / 1 error",
        "==================================== ERRORS ====================================",
        "________________________ ERROR collecting pkg/core.py _________________________",
        "pkg/core.py:2: in <module>",
        "    import imp",
        "ModuleNotFoundError: No module named 'imp'",
        "=========================== short test summary info ============================",
        "ERROR pkg/core.py",
        "1 failed, 0 passed in 0.10s",
    ]
)

# A fully passing run (used after an accepted modernization).
_RUN_PASSING = "\n".join(
    [
        "============================= test session starts ==============================",
        "collected 3 items",
        "tests/test_mod.py ...                                                     [100%]",
        "============================== 3 passed in 0.08s ===============================",
    ]
)


class _ScriptedRunTests:
    """Callable standing in for ``sandbox.run_tests``: returns scripted outputs.

    Each call consumes the next ``(exit_code, output)`` pair. The final pair is
    repeated if the runner calls more times than scripted (defensive).
    """

    def __init__(self, outputs):
        self._outputs = list(outputs)
        self.calls = 0

    def __call__(self, work, name, *a, **k):
        self.calls += 1
        idx = min(self.calls - 1, len(self._outputs) - 1)
        return self._outputs[idx]


@pytest.fixture
def stub_sandbox(monkeypatch, tmp_path):
    """Replace every Docker-dependent seam with host-only fakes.

    * ``runner.RUNS_DIR`` -> a tmp dir, so no real run is written under ``runs/``.
    * ``sandbox.ensure_base_image`` -> no-op.
    * ``sandbox.extract_sdist`` -> builds a tiny package tree under
      ``work/src/pkg-1.0/`` with one source module and one Python-2-flavoured
      test module, then returns the version string.
    * ``source.pypi_info`` -> a minimal metadata dict (no network).

    The caller sets ``sandbox.run_tests`` to a ``_ScriptedRunTests`` with the
    scenario's output sequence.
    """
    # The runner reads/cleans RUNS_DIR; the EventWriter writes events under its
    # own module-level _RUNS. Point BOTH at the same tmp dir so the whole run is
    # contained and nothing lands under the repo's real runs/ folder.
    monkeypatch.setattr(runner, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(events, "_RUNS", tmp_path / "runs")

    monkeypatch.setattr(sandbox, "ensure_base_image", lambda: None)

    def _fake_extract(pkg, work, name):
        root = Path(work) / "src" / "pkg-1.0"
        (root / "pkg").mkdir(parents=True, exist_ok=True)
        (root / "tests").mkdir(parents=True, exist_ok=True)
        (root / "pkg" / "__init__.py").write_text("", encoding="utf-8")
        (root / "pkg" / "core.py").write_text(
            "import imp\n\n\ndef hello():\n    return 'hi'\n", encoding="utf-8"
        )
        # A test module that is broken on 3.13 by a moved import + an alias.
        (root / "tests" / "test_mod.py").write_text(
            "import unittest\n"
            "from flask.ext.cache import Cache\n\n\n"
            "class T(unittest.TestCase):\n"
            "    def test_it(self):\n"
            "        self.assertEquals(1, 1)\n",
            encoding="utf-8",
        )
        return "1.0"

    monkeypatch.setattr(sandbox, "extract_sdist", _fake_extract)
    monkeypatch.setattr(
        source, "pypi_info",
        lambda pkg, work=None, cname="x": {"info": {"version": "1.0"}, "urls": []},
    )
    return monkeypatch


def _accepted_result(transforms):
    """An accepted ModernizeResult with a passing VerifierResult."""
    return ModernizeResult(
        accepted=True,
        transforms_applied=list(transforms),
        reason=None,
        checks=VerifierResult(
            accepted=True,
            byte_identity_ok=True,
            counts_ok=True,
            literals_ok=True,
            failed_check=None,
        ),
    )


def _rejected_result(failed_check):
    """A rejected ModernizeResult naming the failed check."""
    return ModernizeResult(
        accepted=False,
        transforms_applied=[],
        reason=failed_check,
        checks=VerifierResult(
            accepted=False,
            byte_identity_ok=failed_check != "byte_identity",
            counts_ok=failed_check != "counts",
            literals_ok=failed_check != "literals",
            failed_check=failed_check,
        ),
    )


def _events_of(result):
    """Read back the events.jsonl the runner wrote for this run."""
    path = runner.RUNS_DIR / result["run_id"] / "events.jsonl"
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


# ===========================================================================
# ACTIVATION — Req 1.1, 1.2, 1.3
# ===========================================================================
def test_modernizer_runs_only_when_blocked_by_test(stub_sandbox, monkeypatch):
    """Feature: t001-test-modernizer — activation in Blocked_By_Test.

    WHEN the first unresolved error's owner is a test file AND no source-only
    rule can reach it, THE runner calls ``modernize.try_modernize`` against the
    package's test set (Req 1.1). Here the modernizer accepts and the re-run
    passes, so the run is reported "revived (tests modernized)".
    """
    run_tests = _ScriptedRunTests([
        (1, _BASELINE_TEST_OWNED),  # baseline: test-owned break -> blocked-by-test
        (0, _RUN_PASSING),          # post-modernize re-run: passes
    ])
    monkeypatch.setattr(sandbox, "run_tests", run_tests)

    seen = {}

    def _fake_try_modernize(tree, ctx):
        # Record that the runner reached the modernizer and what it passed:
        # the live tree's test files and the pristine texts for them.
        seen["called"] = True
        seen["test_files"] = tree.test_files()
        seen["pristine_tests"] = {
            rel for rel in ctx["pristine_texts"] if tree.is_test(rel)
        }
        return _accepted_result(["alias_rename", "moved_import"])

    monkeypatch.setattr(modernize, "try_modernize", _fake_try_modernize)

    result = runner.revive("pkg")

    assert seen.get("called") is True, "modernizer must run in Blocked_By_Test"
    # It was handed the package's test files (the frozen oracle), not source.
    assert "tests/test_mod.py" in seen["test_files"]
    assert "tests/test_mod.py" in seen["pristine_tests"]
    # Accepted + passing -> revived, with the modernization recorded (Req 10.1-10.3).
    assert result["status"] == "revived"
    assert result["tests_modernized"] is True
    assert result["modernize_transforms"] == ["alias_rename", "moved_import"]
    assert result["report_status"] == "revived (tests modernized)"


def test_modernizer_deferred_when_owner_is_source_file(stub_sandbox, monkeypatch):
    """Feature: t001-test-modernizer — defer to source rules (Req 1.3).

    WHERE the first unresolved error's owner is a non-test source file, THE
    runner must NOT call the modernizer; it defers to the source-only rules.
    We assert ``try_modernize`` is never invoked. (The source rule may or may
    not resolve the error — that is the source tier's concern — so we assert on
    the *non-activation*, not on the final verdict.)
    """
    run_tests = _ScriptedRunTests([
        (1, _BASELINE_SOURCE_OWNED),  # baseline: source-owned break
        (1, _BASELINE_SOURCE_OWNED),  # any re-run after a rule: still irrelevant here
    ])
    monkeypatch.setattr(sandbox, "run_tests", run_tests)

    called = {"flag": False}

    def _must_not_run(tree, ctx):  # pragma: no cover - asserted never called
        called["flag"] = True
        return _accepted_result(["alias_rename"])

    monkeypatch.setattr(modernize, "try_modernize", _must_not_run)

    result = runner.revive("pkg")

    assert called["flag"] is False, "modernizer must not run for a source-file break"
    # The modernization fields stay falsy because the tier never ran.
    assert result.get("tests_modernized") is False
    assert result.get("modernize_transforms") == []
    assert "report_status" not in result


def test_modernizer_rejection_falls_through_to_blocked(stub_sandbox, monkeypatch):
    """Feature: t001-test-modernizer — rejection leaves the run blocked (Req 1.3 / 9.2).

    WHEN the modernizer runs in Blocked_By_Test but the Verifier rejects the
    modernization (or nothing changed), THE runner falls through to the existing
    ``blocked`` verdict and leaves ``tests_modernized`` false. The suite is never
    re-run, so only the baseline test run happens.
    """
    run_tests = _ScriptedRunTests([
        (1, _BASELINE_TEST_OWNED),  # baseline: test-owned break
    ])
    monkeypatch.setattr(sandbox, "run_tests", run_tests)

    def _reject(tree, ctx):
        return _rejected_result("byte_identity")

    monkeypatch.setattr(modernize, "try_modernize", _reject)

    result = runner.revive("pkg")

    assert result["status"] == "blocked"
    assert result["tests_modernized"] is False
    assert result["modernize_transforms"] == []
    assert "report_status" not in result
    # Rejection path must not trigger a second (post-modernize) suite run.
    assert run_tests.calls == 1


def test_accepted_run_writes_modernize_fields_into_verdict_event(stub_sandbox, monkeypatch):
    """Feature: t001-test-modernizer — the verdict EVENT carries the fields (Req 10.1, 10.2).

    On an accepted-and-passing modernization the runner emits a ``verdict`` event
    whose ``tests_modernized`` is true and whose ``modernize_transforms`` lists
    the applied categories (the contract schema already declares these additive
    fields). The emitted event must validate against the local schema copy too.
    """
    run_tests = _ScriptedRunTests([
        (1, _BASELINE_TEST_OWNED),
        (0, _RUN_PASSING),
    ])
    monkeypatch.setattr(sandbox, "run_tests", run_tests)
    monkeypatch.setattr(
        modernize, "try_modernize",
        lambda tree, ctx: _accepted_result(["alias_rename", "moved_import"]),
    )

    result = runner.revive("pkg")
    events = _events_of(result)
    verdict = next(e for e in events if e["type"] == "verdict")

    assert verdict["status"] == "revived"
    assert verdict["tests_modernized"] is True
    assert verdict["modernize_transforms"] == ["alias_rename", "moved_import"]
    # The event the runner actually wrote validates against the local copy.
    assert _validates(verdict)


# ===========================================================================
# EXAMPLE / VERDICT PAYLOAD — Req 10.1, 10.2, 10.3, 12.4
# ===========================================================================
def test_modernized_verdict_payload_validates_against_local_schema():
    """Req 10.1, 10.2, 12.4 — a modernized verdict payload validates.

    A verdict carrying ``tests_modernized=true`` and a ``modernize_transforms``
    list drawn from the four category names satisfies the local schema copy.
    """
    event = _verdict_event(
        tests_modernized=True,
        modernize_transforms=["alias_rename", "two_to_three", "moved_import", "open_mode"],
    )
    assert _validates(event)


def test_legacy_verdict_without_new_fields_still_validates():
    """Req 12.4 (additive) — a verdict WITHOUT the new fields still validates.

    The schema extension must be additive: events that omit ``tests_modernized``
    and ``modernize_transforms`` remain valid.
    """
    event = _verdict_event()
    assert "tests_modernized" not in event
    assert "modernize_transforms" not in event
    assert _validates(event)


def test_verdict_with_unknown_transform_name_is_rejected():
    """Req 12.4 — a transform name outside the four categories is rejected."""
    event = _verdict_event(
        tests_modernized=True,
        modernize_transforms=["alias_rename", "not_a_real_transform"],
    )
    assert not _validates(event)


def test_verdict_with_wrong_tests_modernized_type_is_rejected():
    """Req 12.4 — a non-boolean ``tests_modernized`` is rejected."""
    event = _verdict_event(tests_modernized="yes")
    assert not _validates(event)


def test_verdict_with_non_array_modernize_transforms_is_rejected():
    """Req 12.4 — a non-array ``modernize_transforms`` is rejected."""
    event = _verdict_event(tests_modernized=True, modernize_transforms="alias_rename")
    assert not _validates(event)


# ===========================================================================
# PERSISTED DIFF — runs/<run_id>/modernize.diff is written whenever it runs
# ===========================================================================
def test_accepted_modernization_persists_unified_diff(stub_sandbox, monkeypatch):
    run_tests = _ScriptedRunTests([
        (1, _BASELINE_TEST_OWNED),
        (0, _RUN_PASSING),
    ])
    monkeypatch.setattr(sandbox, "run_tests", run_tests)

    def _accept(tree, ctx):
        rel = "tests/test_mod.py"
        modernize._write_test_files(
            tree, {rel: tree.read(rel).replace("assertEquals", "assertEqual")})
        return _accepted_result(["alias_rename"])

    monkeypatch.setattr(modernize, "try_modernize", _accept)

    result = runner.revive("pkg")
    diff = (runner.RUNS_DIR / result["run_id"] / "modernize.diff").read_text(
        encoding="utf-8")
    assert "--- a/tests/test_mod.py\n+++ b/tests/test_mod.py\n" in diff
    assert "-        self.assertEquals(1, 1)\n" in diff
    assert "+        self.assertEqual(1, 1)\n" in diff
    assert "pkg/core.py" not in diff  # test files only


def test_rejected_modernization_persists_empty_diff(stub_sandbox, monkeypatch):
    # Rejection restores the pristine tests, so the persisted diff is empty:
    # the modernizer ran, nothing was kept.
    monkeypatch.setattr(sandbox, "run_tests",
                        _ScriptedRunTests([(1, _BASELINE_TEST_OWNED)]))
    monkeypatch.setattr(modernize, "try_modernize",
                        lambda tree, ctx: _rejected_result("byte_identity"))

    result = runner.revive("pkg")
    path = runner.RUNS_DIR / result["run_id"] / "modernize.diff"
    assert path.exists()
    assert path.read_text(encoding="utf-8") == ""
