"""Worker-written Call_Scripts (necro revive --calls): validate_supplied, the
receiver-chain literal check, the flat verdict fields, and the CLI hand-off."""
from __future__ import annotations

import pytest

import engine.cli as cli
import engine.events as events
from engine.behavior import run_behavior_match
from engine.behavior.validator import CallScriptRejected, validate_or_raise, validate_supplied


def calls(n, fmt='slugify.slugify("Hello {i}")'):
    return "".join(fmt.format(i=i) + "\n" for i in range(n))


def test_supplied_script_indexes_each_statement_and_names_the_module():
    script = validate_supplied(calls(20) + 'slugify.Slugifier(1, sep="-").run(\n    "a b")\n')
    assert script.module_name == "slugify"
    assert len(script.calls) == 21
    assert script.calls[0].index == 1 and script.calls[0].text == 'slugify.slugify("Hello 0")'
    assert script.calls[-1].text == 'slugify.Slugifier(1, sep="-").run(\n    "a b")'


@pytest.mark.parametrize("bad, why", [
    (calls(20) + 'slugify.slugify("A b")  # -> "a-b"\n', "comment"),
    (calls(20) + 'slugify.slugify("A") == "a"\n', "comparison"),
    (calls(20) + 'assert slugify.slugify("A")\n', "assert"),
    (calls(20) + 'x = slugify.slugify("A")\n', "not a bare public call"),
    (calls(20) + 'other.f(1)\n', "exactly one module"),
    (calls(19), "19 calls"),
    (calls(51), "51 calls"),
])
def test_supplied_script_rejections(bad, why):
    with pytest.raises(CallScriptRejected, match=why):
        validate_supplied(bad)


def test_receiver_chain_arguments_must_be_literal():
    with pytest.raises(CallScriptRejected, match="non-literal argument"):
        validate_or_raise("pkg.C(pkg.other()).m(1)\n", {"pkg"})
    validate_or_raise('pkg.C(1, k=[2]).m("x")\n', {"pkg"})


def test_supplied_rejection_is_a_failed_verdict_with_zero_counts(tmp_path, monkeypatch):
    monkeypatch.setattr(events, "_RUNS", tmp_path)
    w = events.EventWriter("c001-sup", "pkg")
    ctx = {"work": tmp_path, "call_script": calls(3)}
    v = run_behavior_match("pkg", object(), ctx, w, "c001-sup", {}, lambda: None)
    assert v["status"] == "failed" and "3 calls" in v["reason"]
    assert (v["behavior_calls_kept"], v["behavior_calls_matched"],
            v["behavior_calls_dropped"]) == (0, 0, 0)


def test_cli_reads_calls_file(tmp_path, monkeypatch):
    seen = {}

    def fake_revive(pkg, log=None, calls=None):
        seen.update(pkg=pkg, calls=calls)
        return {"run_id": "r", "status": "failed", "reason": "x", "rules_used": 0,
                "before": {}, "after": {}}

    f = tmp_path / "c.py"
    f.write_text(calls(20), encoding="utf-8")
    monkeypatch.setattr(cli, "revive", fake_revive)
    cli.main(["revive", "slugify", "--calls", str(f)])
    assert seen == {"pkg": "slugify", "calls": calls(20)}
