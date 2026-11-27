"""Validates dashboard fixtures against the contract schemas (CONTRACT.md).

Contract surfaces checked here:
  - every line of dashboard/fixtures/runs/<run_id>/events.jsonl validates
    against contract/run-event.schema.json
  - dashboard/fixtures/packages.json validates against
    contract/packages.schema.json
  - invariants the schemas cannot express: seq starts at 0 and grows by 1,
    ts is strictly increasing, run_id matches its directory, final
    verdict.status agrees with packages.json status
"""
import json
from datetime import datetime
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

REPO = Path(__file__).resolve().parents[1]
CONTRACT = REPO / "contract"
FIXTURES = REPO / "dashboard" / "fixtures"

EVENT_SCHEMA = json.loads(
    (CONTRACT / "run-event.schema.json").read_text(encoding="utf-8"))
PACKAGES_SCHEMA = json.loads(
    (CONTRACT / "packages.schema.json").read_text(encoding="utf-8"))
EVENT_VALIDATOR = Draft202012Validator(EVENT_SCHEMA)
PACKAGES_VALIDATOR = Draft202012Validator(PACKAGES_SCHEMA)


def run_dirs():
    runs = FIXTURES / "runs"
    return sorted(d for d in runs.iterdir() if d.is_dir())


def load_events(run_dir: Path) -> list[dict]:
    path = run_dir / "events.jsonl"
    lines = [ln for ln in path.read_text(encoding="utf-8").splitlines()
             if ln.strip()]
    return [json.loads(ln) for ln in lines]


def test_schemas_are_draft202012():
    assert EVENT_SCHEMA["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert PACKAGES_SCHEMA["$schema"] == EVENT_SCHEMA["$schema"]


def test_fixture_runs_exist():
    assert len(run_dirs()) == 5


@pytest.mark.parametrize("run_dir", run_dirs(), ids=lambda d: d.name)
def test_events_conform_to_schema(run_dir: Path):
    events = load_events(run_dir)
    assert events, "an events.jsonl fixture must contain at least one event"
    for event in events:
        EVENT_VALIDATOR.validate(event)


@pytest.mark.parametrize("run_dir", run_dirs(), ids=lambda d: d.name)
def test_seq_starts_at_zero_and_increments_by_1(run_dir: Path):
    seqs = [e["seq"] for e in load_events(run_dir)]
    assert seqs == list(range(len(seqs)))


@pytest.mark.parametrize("run_dir", run_dirs(), ids=lambda d: d.name)
def test_ts_strictly_increasing_utc(run_dir: Path):
    tss = [e["ts"] for e in load_events(run_dir)]
    parsed = [datetime.fromisoformat(t) for t in tss]
    assert parsed == sorted(parsed), "ts must increase"
    assert len(set(parsed)) == len(parsed), "ts must strictly increase"
    for raw, dt in zip(tss, parsed):
        assert raw.endswith("Z"), f"ts must be UTC (Z suffix), got {raw}"
        assert dt.tzinfo is not None


@pytest.mark.parametrize("run_dir", run_dirs(), ids=lambda d: d.name)
def test_envelope_matches_run_dir(run_dir: Path):
    events = load_events(run_dir)
    for e in events:
        assert e["run_id"] == run_dir.name, "run_id must match the directory"
    assert len({e["pkg"] for e in events}) == 1, "one package per run"
    assert events[-1]["type"] == "verdict", "a run file ends with a verdict"


def test_packages_json_conforms_to_schema():
    PACKAGES_VALIDATOR.validate(json.loads(
        (FIXTURES / "packages.json").read_text(encoding="utf-8")))


def test_packages_cover_the_eight_expected_entries():
    pkgs = json.loads((FIXTURES / "packages.json").read_text(encoding="utf-8"))
    assert len(pkgs) == 9
    assert len([p for p in pkgs if p["status"] == "dead"]) == 4
    assert {p["name"] for p in pkgs} == {
        "pathtools", "Flask-Cache", "unittest2", "metaphone",
        "mox", "nose", "sure", "logbook", "slimit",
    }


def test_latest_run_ids_resolve_and_verdicts_match_status():
    pkgs = json.loads((FIXTURES / "packages.json").read_text(encoding="utf-8"))
    by_status = {
        "pathtools": "revived", "Flask-Cache": "blocked",
        "unittest2": "failed", "metaphone": "revived", "sure": "revived",
    }
    checked = 0
    for pkg in pkgs:
        if pkg["latest_run_id"] is None:
            assert pkg["status"] == "dead", \
                "a package with no run cannot have a non-dead status"
            continue
        run_dir = FIXTURES / "runs" / pkg["latest_run_id"]
        assert run_dir.is_dir(), \
            f"latest_run_id {pkg['latest_run_id']} has no fixture run"
        verdicts = [e for e in load_events(run_dir) if e["type"] == "verdict"]
        assert len(verdicts) == 1, "the last event of a run is its one verdict"
        if pkg["name"] in by_status:
            assert verdicts[0]["status"] == by_status[pkg["name"]]
            assert pkg["status"] == by_status[pkg["name"]]
        checked += 1
    assert checked == 5, "all fixture runs referenced by packages.json count"


def test_modernized_verdict_fields_validate():
    """Additive (t001 task 13): verdicts MAY carry tests_modernized +
    modernize_transforms; only the four registered category names pass."""
    verdict = load_events(FIXTURES / "runs" / "2026-11-26-metaphone")[-1]
    assert verdict["tests_modernized"] is True
    assert verdict["modernize_transforms"] == ["alias_rename"]
    EVENT_VALIDATOR.validate(verdict)


def test_modernize_fields_are_additive():
    """Events without the t001 fields (every pre-t001 fixture) still validate."""
    for run_dir in run_dirs():
        if run_dir.name == "2026-11-26-metaphone":
            continue
        for event in load_events(run_dir):
            assert "tests_modernized" not in event
            assert "modernize_transforms" not in event
            EVENT_VALIDATOR.validate(event)


def test_modernize_transforms_reject_unknown_category():
    invalid = load_events(FIXTURES / "runs" / "2026-11-26-metaphone")[-1]
    invalid = dict(invalid)
    invalid["modernize_transforms"] = ["alias_rename", "made_up_category"]
    with pytest.raises(Exception):
        EVENT_VALIDATOR.validate(invalid)
    invalid["modernize_transforms"] = []
    EVENT_VALIDATOR.validate(invalid)


# --- engine-written runs (contract also governs everything under runs/) ---

RUNS_DIR = REPO / "runs"


def engine_run_dirs():
    if not RUNS_DIR.is_dir():
        return []
    return sorted(d for d in RUNS_DIR.iterdir()
                  if d.is_dir() and (d / "events.jsonl").is_file())


def test_engine_runs_conform_contract():
    for run_dir in engine_run_dirs():
        events = load_events(run_dir)
        assert events
        for event in events:
            EVENT_VALIDATOR.validate(event)
        assert [e["seq"] for e in events] == list(range(len(events)))
        tss = [datetime.fromisoformat(e["ts"]) for e in events]
        assert tss == sorted(tss) and len(set(tss)) == len(tss)
        assert all(e["run_id"] == run_dir.name for e in events)
        assert len({e["pkg"] for e in events}) == 1
        assert events[-1]["type"] == "verdict"
        verdicts = [e for e in events if e["type"] == "verdict"]
        assert len(verdicts) == 1


def test_engine_packages_json_conforms_contract():
    path = RUNS_DIR / "packages.json"
    if not path.exists():
        pytest.skip("no engine packages.json yet")
    PACKAGES_VALIDATOR.validate(json.loads(path.read_text(encoding="utf-8")))


def test_test_dependency_event_validates():
    """Additive (r010 task 6.2): a test_dependency event records a distribution
    installed into the TEST environment only, distinct from install_requires."""
    event = next(
        e for e in load_events(FIXTURES / "runs" / "2026-11-27-sure")
        if e["type"] == "test_dependency")
    assert event["distribution"] == "mock"
    assert event["module"] == "mock"
    assert event["rule_id"] == "MR-2026-010-missing-dependency"
    assert event["test_file"] == "tests/test_assertions.py"
    EVENT_VALIDATOR.validate(event)


def test_test_dependency_distinct_from_install_requires():
    """The test_dependency fixture run edits no package file: a test-only
    dependency is never recorded as a rule_applied source edit."""
    events = load_events(FIXTURES / "runs" / "2026-11-27-sure")
    assert any(e["type"] == "test_dependency" for e in events)
    assert not any(e["type"] == "rule_applied" for e in events), \
        "a test-only dependency changes no package file, so no rule_applied"


def test_test_dependency_event_is_additive():
    """Pre-r010 fixtures carry no test_dependency event and still validate."""
    for run_dir in run_dirs():
        if run_dir.name == "2026-11-27-sure":
            continue
        for event in load_events(run_dir):
            assert event["type"] != "test_dependency"
            EVENT_VALIDATOR.validate(event)


def test_test_dependency_event_requires_its_fields():
    """distribution, module, and a well-formed rule_id are required; a bad
    rule_id or a missing field is rejected."""
    base = {"ts": "2026-11-27T09:10:27.000Z", "run_id": "td-smoke",
            "seq": 0, "pkg": "sure", "type": "test_dependency"}
    EVENT_VALIDATOR.validate(dict(base, distribution="PyYAML", module="yaml",
                                  rule_id="MR-2026-010-missing-dependency"))
    # test_file is optional
    EVENT_VALIDATOR.validate(dict(base, distribution="PyYAML", module="yaml",
                                  rule_id="MR-2026-010-missing-dependency",
                                  test_file="tests/test_yaml.py"))
    for bad in (
        dict(base, module="yaml", rule_id="MR-2026-010-missing-dependency"),
        dict(base, distribution="PyYAML",
             rule_id="MR-2026-010-missing-dependency"),
        dict(base, distribution="PyYAML", module="yaml"),
        dict(base, distribution="PyYAML", module="yaml", rule_id="r010"),
    ):
        with pytest.raises(Exception):
            EVENT_VALIDATOR.validate(bad)


def test_events_with_runner_field_validate():
    """Additive runner field (pytest|unittest) accepted on baseline + tests_run."""
    import json
    from tests.test_contract import EVENT_VALIDATOR  # reuse module-level validator
    base = {"ts": "2026-11-25T10:00:00.000Z", "run_id": "runner-smoke",
            "seq": 0, "pkg": "pkg", "type": "tests_run"}
    EVENT_VALIDATOR.validate(dict(base, runner="pytest", collected=1, passed=1,
                                  failed=0, errors=0, duration_s=0.1,
                                  output_tail=["ok"]))
    EVENT_VALIDATOR.validate(dict(base, type="baseline", runner="unittest",
                                  install_ok=True, collected=1, passed=1, failed=0,
                                  errors=0, first_error=""))
    try:
        EVENT_VALIDATOR.validate(dict(base, runner="nose"))
    except Exception:
        pass
    else:
        raise AssertionError("bad runner accepted")
