"""Engine-side tests for r006-pep594-modules (tasks 5-7 of its tasks.md).

These tests are the engine's tests, not a revived package's tests - the
migration policy's "never edit tests" rule does not apply to this file.
"""
import pytest

from engine.guard import SourceTree
from engine.rules import RULES

R006 = next(r for r in RULES if r.RULE_ID == "MR-2026-006-pep594-modules")


def tree(tmp_path, files):
    """Write the given {relpath: text} files and return a SourceTree."""
    for rel, text in files.items():
        dest = tmp_path / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8", newline="")
    return SourceTree(tmp_path)


# --- task 5.1: matcher -------------------------------------------------------

def test_matches_true_for_pep594_modules():
    for mod in ("cgi", "imghdr", "telnetlib"):
        err = f"ModuleNotFoundError: No module named '{mod}'"
        assert R006.matches(err) is True, mod


def test_matches_false_for_imp_and_unrelated():
    assert R006.matches("ModuleNotFoundError: No module named 'imp'") is False
    assert R006.matches("ValueError: invalid mode: 'U'") is False


# --- task 5.2: cgi.escape stdlib rewrites ------------------------------------

def test_cgi_escape_becomes_html_escape_with_quote_false(tmp_path):
    src = "import cgi\n\ndef f(s):\n    return cgi.escape(s)\n"
    t = tree(tmp_path, {"pkg/mod.py": src})
    changed = R006.apply(t)
    assert changed == ["pkg/mod.py"]
    out = t.read("pkg/mod.py")
    assert "html.escape(s, quote=False)" in out
    assert "cgi.escape" not in out
    assert "import html" in out


def test_cgi_escape_quote_true_preserved(tmp_path):
    src = "import cgi\n\ndef f(s):\n    return cgi.escape(s, quote=True)\n"
    t = tree(tmp_path, {"pkg/mod.py": src})
    changed = R006.apply(t)
    assert changed == ["pkg/mod.py"]
    out = t.read("pkg/mod.py")
    assert "html.escape(s, quote=True)" in out
    assert "quote=False" not in out


def test_import_html_added_when_missing_and_not_duplicated(tmp_path):
    src = "def f(s):\n    return cgi.escape(s)\n"
    t = tree(tmp_path, {"pkg/mod.py": src})
    R006.apply(t)
    out = t.read("pkg/mod.py")
    assert out.startswith("import html")
    assert out.count("import html") == 1


# --- task 6.1: backport path --------------------------------------------------

def test_backport_added_to_setup_py_source_untouched(tmp_path):
    # backport-only case: the module imports cgi but makes no mapped cgi.escape
    # call, so only the metadata path may fire (changed == ["setup.py"]).
    files = {
        "setup.py": "from setuptools import setup\n"
                    "setup(name='x', install_requires=['ply>=3.4'])\n",
        "pkg/old.py": "import cgi\n\n\ndef escape(s):\n    return s\n",
    }
    t = tree(tmp_path, files)
    changed = R006.apply(t)
    assert changed == ["setup.py"]
    meta = t.read("setup.py")
    assert "legacy-cgi" in meta and "ply>=3.4" in meta
    # the source module is untouched byte-for-byte (Req 3.4)
    assert t.read("pkg/old.py") == files["pkg/old.py"]


def test_backport_and_stdlib_fire_together_when_both_mapped(tmp_path):
    # when a module both imports cgi AND calls the mapped cgi.escape, the two
    # dispatch loops are independent by design: the stdlib rewrite lands in the
    # source file and the backport lands in build metadata.
    files = {
        "setup.py": "setup(name='x', install_requires=['ply>=3.4'])\n",
        "pkg/old.py": "import cgi\n\n\ndef escape_html(s):\n    return cgi.escape(s)\n",
    }
    t = tree(tmp_path, files)
    changed = sorted(R006.apply(t))
    assert changed == ["pkg/old.py", "setup.py"]
    assert "html.escape(s, quote=False)" in t.read("pkg/old.py")
    assert "legacy-cgi" in t.read("setup.py")


def test_backport_imghdr_uses_standard_imghdr(tmp_path):
    files = {
        "setup.cfg": "[metadata]\nname = x\n\n[options]\ninstall_requires =\n    six\n",
        "pkg/i.py": "import imghdr\n\n\ndef what(p):\n    return imghdr.what(p)\n",
    }
    t = tree(tmp_path, files)
    changed = R006.apply(t)
    assert changed == ["setup.cfg"]
    meta = t.read("setup.cfg")
    assert "standard-imghdr" in meta
    assert "six" in meta
    assert t.read("pkg/i.py") == files["pkg/i.py"]


# --- task 6.2: backport no-op when already present ----------------------------

def test_backport_noop_when_requirement_already_present(tmp_path):
    files = {
        "setup.py": "setup(name='x', install_requires=['legacy-cgi'])\n",
        "pkg/old.py": "import cgi\n\n\ndef e(s):\n    return cgi\n",
    }
    t = tree(tmp_path, files)
    changed = R006.apply(t)
    assert changed == []
    assert t.read("setup.py") == files["setup.py"]


# --- task 7.1: refusal edges ---------------------------------------------------

def test_refuses_unmapped_module(tmp_path):
    files = {
        "setup.py": "setup(name='x', install_requires=['six'])\n",
        "pkg/p.py": "import pipes\n\n\ndef page(*a):\n    return pipes.page(*a)\n",
    }
    t = tree(tmp_path, files)
    changed = R006.apply(t)
    assert changed == []
    assert t.read("pkg/p.py") == files["pkg/p.py"]
    assert "pipes" not in t.read("setup.py")


def test_refuses_ambiguous_call_shape(tmp_path):
    src = ("import cgi\n\n\n"
           "def f(s, flag=True):\n    return cgi.escape(s, quote=flag)\n")
    t = tree(tmp_path, {"pkg/mod.py": src})
    changed = R006.apply(t)
    assert changed == []
    assert t.read("pkg/mod.py") == src


# --- task 7.2/7.3: narrow scope and test paths ---------------------------------

def test_unmapped_api_left_alongside_no_change(tmp_path):
    # cgi.parse_qs has no mapping: the file must stay byte-for-byte identical.
    src = "import cgi\n\n\ndef qs(env):\n    return cgi.parse_qs(env)\n"
    t = tree(tmp_path, {"pkg/mod.py": src})
    changed = R006.apply(t)
    assert changed == []
    assert t.read("pkg/mod.py") == src


def test_mapped_use_in_test_file_is_skipped(tmp_path):
    files = {
        "tests/test_app.py": "import cgi\n\n\ndef test_e():\n    return cgi.escape('a')\n",
        "pkg/ok.py": "def hello():\n    return 'hi'\n",
    }
    t = tree(tmp_path, files)
    changed = R006.apply(t)
    assert changed == []
    assert t.read("tests/test_app.py") == files["tests/test_app.py"]
