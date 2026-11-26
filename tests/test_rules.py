"""Rule unit tests on tiny before/after snippets."""
from pathlib import Path

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.guard import SourceTree
from engine.rules import RULES

def _by_rule_id(rule_id):
    return next(r for r in RULES if r.RULE_ID == rule_id)


R1 = _by_rule_id("MR-2026-001-imp-to-importlib")
R2 = _by_rule_id("MR-2026-002-open-u-mode")
R3 = _by_rule_id("MR-2026-003-pep440-version")
R5 = _by_rule_id("MR-2026-005-collections-abc")
R4 = _by_rule_id("MR-2026-004-author-2to3")


def tree(tmp_path, files):
    for rel, text in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return SourceTree(tmp_path)


def test_r001_matches_imp_error():
    assert R1.matches("ModuleNotFoundError: No module named 'imp'")
    assert not R1.matches("ValueError: invalid mode: 'U'")


def test_r001_rewrites_load_source(tmp_path):
    setup = ("import imp\n"
             "ver = imp.load_source('v', 'version.py').__version__\n")
    t = tree(tmp_path, {"setup.py": setup})
    t.checksums()
    changed = R1.apply(t)
    assert changed == ["setup.py"]
    new = t.read("setup.py")
    assert "import imp\n" not in new
    assert "_importlib_load_source(" in new
    assert "spec_from_file_location" in new


def test_r001_refuses_unsupported_imp_usage(tmp_path):
    t = tree(tmp_path, {"mod.py": "import imp\nspec = imp.find_module('x')\n"})
    assert R1.apply(t) == []
    assert "imp.find_module" in t.read("mod.py")  # untouched, not half-fixed


def test_r002_rewrites_u_mode(tmp_path):
    t = tree(tmp_path, {"setup.py": "data = open('pyproject.toml', 'U').read()\n"})
    assert R2.matches("ValueError: invalid mode: 'U'")
    changed = R2.apply(t)
    assert changed == ["setup.py"]
    assert "open('pyproject.toml', 'r').read()" in t.read("setup.py")


def test_r002_rewrites_ru_mode_and_leaves_others(tmp_path):
    t = tree(tmp_path, {"m.py": "a = open('x', 'rU')\nb = 'U'\nc = open('y', 'r')\n"})
    changed = R2.apply(t)
    assert changed == ["m.py"]
    new = t.read("m.py")
    assert "open('x', 'r')" in new
    assert "b = 'U'" in new  # not an open() call: untouched
    assert "open('y', 'r')" in new


def test_r003_replaces_object_version_with_pep440(tmp_path):
    setup = ('__version__ = "1.1.0"\n\n'
             "class late_version:\n"
             "    def __str__(self):\n"
             "        return __version__\n\n"
             "setup(\n    name='unittest2',\n    version=late_version(),\n)\n")
    t = tree(tmp_path, {"setup.py": setup})
    assert R3.matches("Invalid version: <__main__.late_version object at 0x7f...>")
    changed = R3.apply(t)
    assert changed == ["setup.py"]
    new = t.read("setup.py")
    assert 'version="1.1.0"' in new


def test_r003_refuses_when_no_version_literal(tmp_path):
    setup = ("class late_version:\n"
             "    def __str__(self):\n"
             "        return 'not a version'\n"
             "setup(name='x', version=late_version(),)\n")
    t = tree(tmp_path, {"setup.py": setup})
    assert R3.apply(t) == []


def test_r003_noop_when_already_a_string(tmp_path):
    t = tree(tmp_path, {"setup.py": "setup(name='x', version='2.0.0')\n"})
    assert R3.apply(t) == []
