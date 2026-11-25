"""Sweep-round rule tests: r005-collections-abc + r004-author-2to3 guardrails.

r004's container side (stock 2to3 run) is exercised by the real runs; these
tests cover the in-code guardrails and r005 transformations.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.guard import SourceTree
from engine.rules import RULES

R5, R4 = RULES[3], RULES[4]


def tree(tmp_path, files):
    for rel, text in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return SourceTree(tmp_path)


# --- r005 ---

def test_r005_matches_collections_error():
    assert R5.matches("AttributeError: module 'collections' has no attribute 'MutableMapping'")
    assert R5.matches("ImportError: cannot import name 'Mapping' from 'collections'")
    assert not R5.matches("ValueError: invalid mode: 'U'")


def test_r005_rewrites_attribute_uses(tmp_path):
    t = tree(tmp_path, {"mod.py": (
        "import collections\n"
        "d = collections.MutableMapping()\n"
        "ok = collections.abc.Mapping\n"
        "notattr = othercollections.MutableMapping\n")})
    changed = R5.apply(t)
    assert changed == ["mod.py"]
    new = t.read("mod.py")
    assert "collections.abc.MutableMapping()" in new
    assert "collections.abc.Mapping\n" in new  # abc. prefix preserved
    assert "othercollections.MutableMapping" in new  # different module untouched


def test_r005_rewrites_moved_import_lines(tmp_path):
    t = tree(tmp_path, {
        "a.py": "from collections import Mapping, Sequence, Callable\n",
        "b.py": "from collections import Mapping, abc\n",  # mixed: untouched
    })
    changed = R5.apply(t)
    assert changed == ["a.py"]
    assert "from collections.abc import Mapping, Sequence, Callable" in t.read("a.py")
    assert "from collections import Mapping, abc" in t.read("b.py")


def test_r005_never_touches_tests(tmp_path):
    t = tree(tmp_path, {"tests/test_a.py": "x = collections.MutableMapping\n"})
    assert R5.apply(t) == []
    assert "collections.MutableMapping" in t.read("tests/test_a.py")


# --- r004 guardrails ---

def test_r004_refuses_when_use_2to3_absent(tmp_path):
    t = tree(tmp_path, {"setup.py": "setup(name='x')\n"})
    ctx = {"pristine_texts": {"setup.py": "setup(name='x')\n"}, "sdist_root": t.root}
    assert R4.pristine_has_use_2to3(ctx["pristine_texts"]) is False
    # apply() with no sandbox context resolves to refusal before any container call:
    assert R4.apply(t, {"pristine_texts": ctx["pristine_texts"]}) == []


def test_r004_refuses_use_2to3_only_in_patched_setup(tmp_path):
    t = tree(tmp_path, {"setup.py": "setup(name='x', use_2to3=True)\n"})  # patched copy
    pristine = {"setup.py": "setup(name='x')\n"}  # pristine lacks it
    assert R4.pristine_has_use_2to3(pristine) is False
    ctx = {"pristine_texts": pristine, "sdist_root": t.root}
    assert R4.apply(t, ctx) == []  # refuses: the pristine baseline must sanction


def test_r004_accepts_use_2to3_in_pristine(tmp_path):
    pristine = {"setup.py": "setup(name='x', use_2to3=True)\n"}
    assert R4.pristine_has_use_2to3(pristine) is True


def test_r004_matches_2to3_errors():
    assert R4.matches("Python 3.X support requires the 2to3 tool.")
    assert R4.matches("setup.py: use_2to3 is no longer supported")


def test_r005_and_r004_apply_signature_tolerates_missing_ctx(tmp_path):
    t = tree(tmp_path, {"m.py": "x = collections.Sequence\n"})
    assert R5.apply(t) == ["m.py"]


# --- first_error_of pip-box extraction (runner) ---

def test_first_error_of_extracts_pip_box_reason():
    from engine.runner import first_error_of
    out = ("===INSTALLFAIL===\n"
           "\xc3\x97 Getting requirements to build wheel did not run successfully.".encode("latin-1").decode("utf-8")
           + "\n  exit code: 1\n"
             "  \u2553\u2500> [1 lines of output]\n"
             "      Python 3.X support requires the 2to3 tool.\n"
             "      [end of output]\n"
             "ERROR: Failed to build")
    assert first_error_of(out) == "Python 3.X support requires the 2to3 tool."
