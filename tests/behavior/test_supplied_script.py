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


@pytest.mark.parametrize("bad", ["pkg.os.system(1)\n", "pkg.f(1).__class__()\n",
                                 "pkg._private(1)\n", "pkg.subprocess.run(1)\n"])
def test_non_public_attributes_rejected(bad):
    with pytest.raises(CallScriptRejected, match="non-public attribute|forbidden"):
        validate_or_raise(bad, {"pkg"})


class FakeTree:
    def __init__(self, rels, texts=None):
        self.rels, self.texts = rels, texts or {}

    def relpaths(self, suffix=".py"):
        return self.rels

    def read(self, rel):
        return self.texts.get(rel, "")


def test_attributes_must_be_defined_by_the_package_source():
    from engine.behavior import check_supplied_against_tree
    tree = FakeTree(["slugify/__init__.py", "slugify/core.py"], {
        "slugify/__init__.py": "import shutil\nfrom .core import slugify\n",
        "slugify/core.py": "class Slugifier:\n    def run(self, s):\n        self.sep = 1\n"
                           "def slugify(s):\n    return s\nMAX = 3\n"})
    ok = validate_supplied(calls(20) + 'slugify.Slugifier().run("x")\nslugify.core.slugify("y")\n')
    check_supplied_against_tree(ok, tree)
    bad = validate_supplied(calls(20) + 'slugify.shutil.rmtree("/work")\n')
    with pytest.raises(CallScriptRejected, match="'rmtree' at line 21 is not defined"):
        check_supplied_against_tree(bad, tree)


def test_supplied_root_must_be_a_module_of_the_package(tmp_path, monkeypatch):
    monkeypatch.setattr(events, "_RUNS", tmp_path)
    w = events.EventWriter("c001-root", "pkg")
    tree = FakeTree(["setup.py", "src/slugify/__init__.py", "src/slugify/core.py"])
    ctx = {"work": tmp_path, "call_script": calls(20, fmt='shutil.rmtree("/w{i}")')}
    v = run_behavior_match("pkg", tree, ctx, w, "c001-root", {}, lambda: None)
    assert v["status"] == "failed"
    assert "'shutil' is not a top-level module of this package (has ['slugify'])" in v["reason"]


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

    def fake_revive(pkg, log=None, calls=None, **_):
        seen.update(pkg=pkg, calls=calls)
        return {"run_id": "r", "status": "failed", "reason": "x", "rules_used": 0,
                "before": {}, "after": {}}

    f = tmp_path / "c.py"
    f.write_text(calls(20), encoding="utf-8")
    monkeypatch.setattr(cli, "revive", fake_revive)
    cli.main(["revive", "slugify", "--calls", str(f)])
    assert seen == {"pkg": "slugify", "calls": calls(20)}
