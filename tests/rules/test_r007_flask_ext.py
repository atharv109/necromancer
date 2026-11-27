"""Engine-side tests for r007-flask-ext (tasks 5-6 of its tasks.md).

These tests are the engine's tests, not a revived package's tests - the
migration policy's "never edit tests" rule does not apply to this file.
"""
import pytest

from engine.guard import GuardViolation, SourceTree
from engine.rules import RULES

R007 = next(r for r in RULES if r.RULE_ID == "MR-2026-007-flask-ext")


def tree(tmp_path, files):
    """Write the given {relpath: text} files and return a SourceTree."""
    for rel, text in files.items():
        dest = tmp_path / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8", newline="")
    return SourceTree(tmp_path)


# --- task 5.1: matcher --------------------------------------------------------

def test_matches_only_flask_ext_errors():
    assert R007.matches("ModuleNotFoundError: No module named 'flask.ext'") is True
    assert R007.matches(
        "ModuleNotFoundError: No module named 'pkg_resources'") is False
    assert R007.matches("AttributeError: 'MetaphoneTestCase' object "
                        "has no attribute 'assertEquals'") is False


# --- task 5.2: from flask.ext.X import Y ---------------------------------------

def test_from_import_rewritten_names_preserved(tmp_path):
    src = "from flask.ext.cache import Cache, cache_for\n\n\ndef make(app):\n    return Cache(app)\n"
    t = tree(tmp_path, {"app/ext.py": src})
    changed = R007.apply(t)
    assert changed == ["app/ext.py"]
    out = t.read("app/ext.py")
    assert out == ("from flask_cache import Cache, cache_for\n\n\n"
                   "def make(app):\n    return Cache(app)\n")


# --- task 5.3: bare import + alias ---------------------------------------------

def test_bare_import_rewritten(tmp_path):
    t = tree(tmp_path, {"app/b.py": "import flask.ext.basicauth\n\n\ndef f():\n    return 1\n"})
    assert R007.apply(t) == ["app/b.py"]
    assert t.read("app/b.py").startswith("import flask_basicauth")


def test_import_alias_preserved(tmp_path):
    t = tree(tmp_path, {"app/c.py": "import flask.ext.cache as cache\n\nx = cache\n"})
    assert R007.apply(t) == ["app/c.py"]
    assert t.read("app/c.py").startswith("import flask_cache as cache")


# --- task 5.4: changed-files list ----------------------------------------------

def test_apply_returns_changed_relpath(tmp_path):
    files = {
        "app/a.py": "from flask.ext.cache import Cache\n",
        "app/plain.py": "def f():\n    return 1\n",
    }
    t = tree(tmp_path, files)
    changed = R007.apply(t)
    assert changed == ["app/a.py"]
    assert t.read("app/plain.py") == files["app/plain.py"]


# --- task 6.1: no flask.ext -> untouched ---------------------------------------

def test_no_flask_ext_is_byte_identical_noop(tmp_path):
    src = "from flask import Flask\n\n\ndef f():\n    return Flask(__name__)\n"
    t = tree(tmp_path, {"app/n.py": src})
    assert R007.apply(t) == []
    assert t.read("app/n.py") == src


# --- task 6.2: test-only flask.ext import is not rewritten ----------------------

def test_test_only_flask_ext_import_not_rewritten(tmp_path):
    files = {
        "tests/test_app.py": "from flask.ext import something\n\n\ndef test_a():\n    assert True\n",
        "app/ok.py": "def g():\n    return 2\n",
    }
    t = tree(tmp_path, files)
    changed = R007.apply(t)
    assert changed == []
    assert t.read("tests/test_app.py") == files["tests/test_app.py"]


# --- task 6.3: writes route through the guarded SourceTree -----------------------

def test_direct_write_to_test_path_raises_guard_violation(tmp_path):
    t = tree(tmp_path, {"pkg/m.py": "x = 1\n"})
    with pytest.raises(GuardViolation):
        t.write("tests/test_app.py", "evil = True\n")
    with pytest.raises(GuardViolation):
        t.write("test_app.py", "evil = True\n")
