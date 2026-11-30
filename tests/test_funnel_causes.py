import importlib.util
from pathlib import Path


SPEC = importlib.util.spec_from_file_location(
    "funnel_causes", Path(__file__).parents[1] / "probe" / "funnel" / "causes.py")
causes = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(causes)


def test_rule_mapping():
    assert causes.cause_for_rules(["MR-2026-001-imp-to-importlib"])[0] == "stdlib"
    assert causes.cause_for_rules(["MR-2026-007-flask-ext"])[0] == "third-party"
    assert causes.cause_for_rules(["MR-2026-003-pep440-version"])[0] == "toolchain"
    assert causes.cause_for_rules(["MR-2026-010-missing-dependency"])[0] == "test"


def test_applied_rule_is_first_decision_step():
    result = causes.classify("demo", "No module named 'cgi'", True,
                             ["MR-2026-007-flask-ext"])
    assert (result["cause"], result["kind"]) == ("third-party", "applied rule")


def test_conflicting_applied_rules_are_unclassified():
    result = causes.classify("demo", "irrelevant", True,
                             ["MR-2026-001-imp-to-importlib", "MR-2026-003-pep440-version"])
    assert result["cause"] == "unclassified"
    assert "conflicting" in result["evidence"]


def test_matcher_step(monkeypatch):
    monkeypatch.setattr(causes, "matching_rule_ids",
                        lambda error, owner: ["MR-2026-005-collections-abc"])
    result = causes.classify("demo", "matcher-owned error")
    assert (result["cause"], result["kind"]) == ("stdlib", "matcher")


def test_text_patterns_and_ambiguity(monkeypatch):
    monkeypatch.setattr(causes, "matching_rule_ids", lambda error, owner: [])
    assert causes.classify("demo", "No module named 'cgi'")["cause"] == "stdlib"
    assert causes.classify("demo", "No module named 'requests'")["cause"] == "third-party"
    ambiguous = causes.classify("demo", "No module named 'requests'; InvalidVersion")
    assert ambiguous["cause"] == "unclassified"


def test_test_pattern_requires_successful_install(monkeypatch):
    monkeypatch.setattr(causes, "matching_rule_ids", lambda error, owner: [])
    assert causes.classify("demo", "AssertionError", True)["cause"] == "test"
    assert causes.classify("demo", "AssertionError", False)["cause"] == "unclassified"


def test_rate_math_and_brought_back_names():
    rows = [
        {"cause": "stdlib", "name": "b", "tier": "failed"},
        {"cause": "stdlib", "name": "A", "tier": "revived"},
    ]
    result = causes.summarize(rows)["stdlib"]
    assert result == {"packages": 2, "brought_back": 1, "rate": 0.5,
                      "names_brought_back": ["A"]}
