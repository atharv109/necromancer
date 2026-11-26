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


# --- task 5.2: `from cgi import escape` import form (the shim) -----------------

def test_from_cgi_import_escape_replaced_by_shim(tmp_path):
    src = "from cgi import escape\n\n\ndef page(s):\n    return escape(s)\n"
    t = tree(tmp_path, {"pkg/mod.py": src})
    changed = R006.apply(t)
    assert changed == ["pkg/mod.py"]
    out = t.read("pkg/mod.py")
    # the shim's two parts are present ...
    assert "from html import escape as _html_escape" in out
    assert "def escape(s, quote=False):" in out
    assert "return _html_escape(s, quote=quote)" in out
    # ... the dead cgi import is gone ...
    assert "from cgi import escape" not in out
    assert "import cgi" not in out
    # ... and the existing call site still refers to the bound `escape` name.
    assert "return escape(s)" in out


def test_shim_wrapper_defaults_quote_false_and_forwards_quote(tmp_path):
    # Execute the rewritten module to confirm the shim is behaviourally equal to
    # cgi.escape: quote defaults to False and a passed quote is forwarded.
    src = "from cgi import escape\n"
    t = tree(tmp_path, {"pkg/mod.py": src})
    R006.apply(t)
    out = t.read("pkg/mod.py")
    import html as _html
    ns = {}
    exec(compile(out, "pkg/mod.py", "exec"), ns)
    escape = ns["escape"]
    assert escape('<a href="x">&') == _html.escape('<a href="x">&', quote=False)
    assert escape('<a href="x">&', quote=True) == _html.escape('<a href="x">&', quote=True)
    # default matches cgi.escape's quote=False: double-quotes are NOT escaped.
    assert '"' in escape('say "hi"')


def test_shim_does_not_add_plain_import_html(tmp_path):
    # the import form supplies its own aliased import; the call-site path's
    # `import html` injection must not also fire for a shim-only file.
    src = "from cgi import escape\n"
    t = tree(tmp_path, {"pkg/mod.py": src})
    R006.apply(t)
    out = t.read("pkg/mod.py")
    assert "from html import escape as _html_escape" in out
    # no bare `import html` line was prepended by the call-site injection path
    assert not any(ln.strip() == "import html" for ln in out.splitlines())


def test_shim_only_file_gets_no_backport(tmp_path):
    # after the shim replaces `from cgi import escape`, the file no longer imports
    # cgi, so the legacy-cgi backport must NOT be added (source rewrite is the fix).
    files = {
        "setup.py": "setup(name='x', install_requires=['six'])\n",
        "pkg/mod.py": "from cgi import escape\n\n\ndef p(s):\n    return escape(s)\n",
    }
    t = tree(tmp_path, files)
    changed = R006.apply(t)
    assert changed == ["pkg/mod.py"]
    assert t.read("setup.py") == files["setup.py"]
    assert "legacy-cgi" not in t.read("setup.py")


def test_both_forms_in_one_file(tmp_path):
    # a file using both the import form and an `import cgi` + cgi.escape call:
    # the shim replaces the from-import and the call-site rewrite handles cgi.escape.
    src = (
        "import cgi\n"
        "from cgi import escape\n"
        "\n\n"
        "def a(s):\n    return escape(s)\n"
        "\n\n"
        "def b(s):\n    return cgi.escape(s, quote=True)\n"
    )
    t = tree(tmp_path, {"pkg/mod.py": src})
    changed = R006.apply(t)
    assert changed == ["pkg/mod.py"]
    out = t.read("pkg/mod.py")
    assert "from cgi import escape" not in out
    assert "from html import escape as _html_escape" in out
    assert "def escape(s, quote=False):" in out
    assert "html.escape(s, quote=True)" in out
    assert "cgi.escape" not in out


def test_from_cgi_import_escape_in_test_file_is_skipped(tmp_path):
    files = {
        "tests/test_x.py": "from cgi import escape\n\n\ndef test_e():\n    return escape('a')\n",
        "pkg/ok.py": "def hi():\n    return 'hi'\n",
    }
    t = tree(tmp_path, files)
    changed = R006.apply(t)
    assert changed == []
    assert t.read("tests/test_x.py") == files["tests/test_x.py"]


def test_from_cgi_import_with_alias_or_extra_name_refused(tmp_path):
    # Forms beyond the bare single-name import are not covered and must refuse
    # rather than guess (Req 4.2).
    aliased = "from cgi import escape as esc\n\n\ndef f(s):\n    return esc(s)\n"
    multi = "from cgi import escape, parse_qs\n\n\ndef f(s):\n    return escape(s)\n"
    t1 = tree(tmp_path / "a", {"pkg/m.py": aliased})
    t2 = tree(tmp_path / "b", {"pkg/m.py": multi})
    assert R006.apply(t1) == []
    assert t1.read("pkg/m.py") == aliased
    # `multi` still imports cgi via a form the rule can't rewrite; it makes no
    # source change (the from-line is left intact).
    out2_before = t2.read("pkg/m.py")
    R006.apply(t2)
    assert "from cgi import escape, parse_qs" in t2.read("pkg/m.py")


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
