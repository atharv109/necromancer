"""Rule unit tests on tiny before/after snippets."""
from pathlib import Path

import pytest

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.guard import GuardViolation, SourceTree
from engine.rules import RULES

def _by_rule_id(rule_id):
    return next(r for r in RULES if r.RULE_ID == rule_id)


R1 = _by_rule_id("MR-2026-001-imp-to-importlib")
R2 = _by_rule_id("MR-2026-002-open-u-mode")
R3 = _by_rule_id("MR-2026-003-pep440-version")
R5 = _by_rule_id("MR-2026-005-collections-abc")
R4 = _by_rule_id("MR-2026-004-author-2to3")
R10 = _by_rule_id("MR-2026-010-missing-dependency")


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


# ---------------------------------------------------------------------------
# r010-missing-dependency (tests per its tasks.md task 7)
# ---------------------------------------------------------------------------

R10 = _by_rule_id("MR-2026-010-missing-dependency")


def test_r010_matches_and_table():
    assert R10.matches("ModuleNotFoundError: No module named 'yaml'")
    assert R10.matches("ModuleNotFoundError: No module named 'dateutil.parser'")
    assert R10.matches("ModuleNotFoundError: No module named 'nose'")
    assert not R10.matches("ModuleNotFoundError: No module named 'numpy'")
    assert not R10.matches("ValueError: invalid mode: 'U'")
    assert R10.MODULE_TO_DIST == {
        "mock": "mock", "six": "six", "nose": "pynose", "yaml": "PyYAML",
        "dateutil": "python-dateutil", "simplejson": "simplejson",
        "lxml": "lxml", "requests": "requests",
    }


def test_r010_appends_to_setup_py_preserving_entries(tmp_path):
    setup = ("setup(\n"
             "    name='x',\n"
             "    install_requires=['ply>=3.4'],\n"
             "    zip_safe=True,\n"
             ")\n")
    t = tree(tmp_path, {"setup.py": setup, "pkg/mod.py": "import yaml\n"})
    ctx = {"first_error": "ModuleNotFoundError: No module named 'yaml'",
           "owner_file": "pkg/mod.py"}
    assert R10.apply(t, ctx) == ["setup.py"]
    new = t.read("setup.py")
    assert '"PyYAML"' in new  # mapped value, not the key
    assert "'ply>=3.4'" in new and "zip_safe=True" in new  # preserved exactly


def test_r010_appends_to_setup_cfg_block(tmp_path):
    cfg = "[metadata]\nname = x\n\n[options]\ninstall_requires =\n    six\n"
    t = tree(tmp_path, {"setup.cfg": cfg, "pkg/mod.py": "import dateutil.parser\n"})
    ctx = {"first_error": "ModuleNotFoundError: No module named 'dateutil.parser'",
           "owner_file": "pkg/mod.py"}
    assert R10.apply(t, ctx) == ["setup.cfg"]
    new = t.read("setup.cfg")
    assert "    six\n" in new and "    python-dateutil\n" in new
    assert "[metadata]" in new


def test_r010_appends_to_pyproject_dependencies(tmp_path):
    pyproject = '[project]\ndependencies = ["six"]\n'
    t = tree(tmp_path, {"pyproject.toml": pyproject, "pkg/mod.py": "import yaml\n"})
    ctx = {"first_error": "ModuleNotFoundError: No module named 'yaml'",
           "owner_file": "pkg/mod.py"}
    assert R10.apply(t, ctx) == ["pyproject.toml"]
    new = t.read("pyproject.toml")
    assert '"PyYAML"' in new and '"six"' in new


def test_r010_dedupes_distribution_present(tmp_path):
    setup = "setup(name='x', install_requires=['PyYAML>=5'])\n"
    t = tree(tmp_path, {"setup.py": setup, "pkg/mod.py": "import yaml\n"})
    ctx = {"first_error": "ModuleNotFoundError: No module named 'yaml'",
           "owner_file": "pkg/mod.py"}
    assert R10.apply(t, ctx) == []
    assert t.read("setup.py") == setup  # byte-for-byte unchanged


def test_r010_refuses_unmapped_or_no_metadata(tmp_path):
    assert not R10.matches("ModuleNotFoundError: No module named 'numpy'")
    t = tree(tmp_path / "t1", {"setup.py": "setup(name='x', install_requires=[])\n",
                               "pkg/mod.py": "import numpy\n"})
    assert R10.apply(t, {"first_error": "ModuleNotFoundError: No module named 'numpy'",
                         "owner_file": "pkg/mod.py"}) == []
    assert "numpy" not in t.read("setup.py")  # no synthesized name
    t2 = tree(tmp_path / "t2", {"pkg/mod.py": "import yaml\n"})
    assert R10.apply(t2, {"first_error": "ModuleNotFoundError: No module named 'yaml'",
                          "owner_file": "pkg/mod.py"}) == []


def test_r010_test_import_changes_no_file(tmp_path):
    files = {"tests/test_app.py": "import six\n", "pkg/ok.py": "x = 1\n"}
    t = tree(tmp_path, files)
    ctx = {"first_error": "ModuleNotFoundError: No module named 'six'",
           "owner_file": "tests/test_app.py"}
    assert R10.apply(t, ctx) == []
    assert t.read("tests/test_app.py") == files["tests/test_app.py"]
    assert not t.exists("setup.py")  # nothing added to install_requires


def test_r010_test_import_signals_ctx_test_dependency(tmp_path):
    t = tree(tmp_path, {"tests/test_app.py": "import six\n"})
    ctx = {"first_error": "ModuleNotFoundError: No module named 'six'",
           "owner_file": "tests/test_app.py"}
    R10.apply(t, ctx)
    assert ctx.get("test_dependencies") == ["six"]


def test_r010_metadata_write_through_guard(tmp_path):
    t = tree(tmp_path, {"setup.py": "setup(name='x', install_requires=[])\n",
                        "pkg/mod.py": "import requests\n",
                        "tests/test_x.py": "pass\n"})
    with pytest.raises(GuardViolation):
        t.write("tests/test_x.py", "evil = True\n")
    ctx = {"first_error": "ModuleNotFoundError: No module named 'requests'",
           "owner_file": "pkg/mod.py"}
    assert R10.apply(t, ctx) == ["setup.py"]
    assert '"requests"' in t.read("setup.py")


# --- r010-missing-dependency (task 7.1: matches() and the MODULE_TO_DIST table) ---


def test_r010_matches_mapped_missing_modules():
    # Mapped top-level module -> match (Req 1.1).
    assert R10.matches("ModuleNotFoundError: No module named 'yaml'")
    # Submodule form: top-level `dateutil` is extracted and found (Req 1.2).
    assert R10.matches("ModuleNotFoundError: No module named 'dateutil.parser'")
    # Differing distribution name (nose -> pynose) still matches (Req 1.3).
    assert R10.matches("ModuleNotFoundError: No module named 'nose'")


def test_r010_refuses_unmapped_and_unrelated_errors():
    # Unmapped top-level module -> no match (Req 1.4).
    assert not R10.matches("ModuleNotFoundError: No module named 'numpy'")
    # Unrelated failure that never parses to a known top-level key (Req 1.5).
    assert not R10.matches("ValueError: invalid mode: 'U'")


def test_r010_module_to_dist_table_has_exactly_eight_entries():
    # Single source of truth with exactly the eight starting entries, including
    # the three deliberately differing import-name -> distribution mappings
    # (Req 2.1, 2.2, 2.3).
    assert R10.MODULE_TO_DIST == {
        "mock": "mock",
        "six": "six",
        "nose": "pynose",
        "yaml": "PyYAML",
        "dateutil": "python-dateutil",
        "simplejson": "simplejson",
        "lxml": "lxml",
        "requests": "requests",
    }


def test_r010_apply_uses_table_value_not_key(tmp_path):
    # `apply` must install the mapped VALUE (PyYAML), never the import-name KEY
    # (yaml), for a differing-name mapping on a source import (Req 2.3).
    setup = "from setuptools import setup\nsetup(name='x', install_requires=['six'])\n"
    t = tree(tmp_path, {"setup.py": setup, "pkg/core.py": "import yaml\n"})
    t.checksums()
    ctx = {
        "first_error": "ModuleNotFoundError: No module named 'yaml'",
        "owner_file": "pkg/core.py",
    }
    changed = R10.apply(t, ctx)
    assert changed == ["setup.py"]
    new = t.read("setup.py")
    assert '"PyYAML"' in new  # the table VALUE was written
    assert "'yaml'" not in new and '"yaml"' not in new  # never the KEY
    assert "'six'" in new  # existing entry preserved
