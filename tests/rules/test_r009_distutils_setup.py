"""Engine-side tests for r009-distutils-setup (tasks 5-7 of its tasks.md).

These are the engine's own tests for the migration rule, not a revived
package's tests - the migration policy's "never edit tests" rule does not apply
to this file. The full behavioral tests (import rewrites, refusal, scope,
policy edges) are added in tasks 5-7; this file establishes the shared
`tree(tmp_path, files)` helper and the registry lookup, plus a smoke test that
makes it runnable now.
"""
import pytest

from engine.guard import SourceTree
from engine.rules import RULES

R009 = next(r for r in RULES if r.RULE_ID == "MR-2026-009-distutils-setup")


def tree(tmp_path, files):
    """Write the given {relpath: text} files and return a SourceTree."""
    for rel, text in files.items():
        dest = tmp_path / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8", newline="")
    return SourceTree(tmp_path)


# --- smoke test: the rule resolves from the registry with the spec's identity --

def test_rule_identity_and_basic_match():
    assert R009.RULE_ID == "MR-2026-009-distutils-setup"
    assert R009.TITLE == (
        "distutils removed in Python 3.12 (PEP 632) -> setuptools equivalents "
        "in setup.py"
    )
    assert R009.SPEC_PATH == ".kiro/specs/r009-distutils-setup/"
    assert R009.matches("ModuleNotFoundError: No module named 'distutils'") is True

# --- task 5.1: matches() true/false behavior (Req 1.1, 1.2, 1.3) -------------

def test_matches_true_for_bare_distutils():
    # Req 1.1: the missing `distutils` package itself is claimed.
    assert R009.matches("ModuleNotFoundError: No module named 'distutils'") is True


def test_matches_true_for_distutils_core_submodule():
    # Req 1.2: a dotted submodule form is also claimed.
    assert (
        R009.matches("ModuleNotFoundError: No module named 'distutils.core'") is True
    )


def test_matches_true_for_distutils_extension_submodule():
    # Req 1.2: another dotted submodule form is claimed.
    assert (
        R009.matches("ModuleNotFoundError: No module named 'distutils.extension'")
        is True
    )


def test_matches_false_for_imp_error():
    # Req 1.3: an unrelated missing-module error (imp) is not claimed.
    assert R009.matches("ModuleNotFoundError: No module named 'imp'") is False


def test_matches_false_for_unrelated_error():
    # Req 1.3: an error with no quoted module name is not claimed.
    assert R009.matches("ValueError: invalid mode: 'U'") is False


def test_matches_false_for_word_correct_prefix_guard():
    # Req 1.1/1.3: a name that merely begins with the letters `distutils`
    # (no dot boundary) is not the distutils package and must not be claimed.
    assert R009.matches("ModuleNotFoundError: No module named 'distutilsfoo'") is False


# --- task 5.2: the three setup.py import rewrites (Req 2.1, 2.2, 2.3, 2.4) ----

def test_rewrite_distutils_core_setup(tmp_path):
    # Req 2.1: `from distutils.core import setup` -> `from setuptools import setup`.
    src = tree(tmp_path, {"setup.py": "from distutils.core import setup\n"})
    changed = R009.apply(src)
    assert changed == ["setup.py"]
    assert src.read("setup.py") == "from setuptools import setup\n"


def test_rewrite_distutils_core_setup_extension_order_preserved(tmp_path):
    # Req 2.2: `from distutils.core import setup, Extension` ->
    # `from setuptools import setup, Extension`, with name order preserved
    # (setup before Extension).
    src = tree(tmp_path, {"setup.py": "from distutils.core import setup, Extension\n"})
    changed = R009.apply(src)
    assert changed == ["setup.py"]
    out = src.read("setup.py")
    assert out == "from setuptools import setup, Extension\n"
    # the imported-name list keeps its original order: setup precedes Extension.
    assert out.index("setup") < out.index("Extension")


def test_rewrite_distutils_extension_extension(tmp_path):
    # Req 2.3: `from distutils.extension import Extension` ->
    # `from setuptools import Extension`.
    src = tree(tmp_path, {"setup.py": "from distutils.extension import Extension\n"})
    changed = R009.apply(src)
    assert changed == ["setup.py"]
    assert src.read("setup.py") == "from setuptools import Extension\n"


def test_rewrite_only_import_line_changes_in_realistic_setup_py(tmp_path):
    # Req 2.4 / 4.1: in a realistic multi-line setup.py, only the import line is
    # rewritten; every other line is preserved byte-for-byte, and no other file
    # appears in the changed list.
    original = (
        "#!/usr/bin/env python\n"
        "from distutils.core import setup\n"
        "\n"
        "setup(\n"
        "    name='money',\n"
        "    version='1.3.0',\n"
        "    packages=['money'],\n"
        "    author='Someone',\n"
        ")\n"
    )
    other = "from money import Money\n\n\ndef amount():\n    return Money(1)\n"
    src = tree(tmp_path, {"setup.py": original, "money/__init__.py": other})
    changed = R009.apply(src)
    assert changed == ["setup.py"]

    expected = original.replace(
        "from distutils.core import setup\n",
        "from setuptools import setup\n",
    )
    out = src.read("setup.py")
    assert out == expected
    # Every line other than the import line is identical to the original.
    orig_lines = original.splitlines()
    out_lines = out.splitlines()
    assert len(orig_lines) == len(out_lines)
    for i, (o, n) in enumerate(zip(orig_lines, out_lines)):
        if i == 1:
            assert o == "from distutils.core import setup"
            assert n == "from setuptools import setup"
        else:
            assert o == n
    # No other file was touched.
    assert src.read("money/__init__.py") == other

# --- task 6.1: refusal for unmapped setup.py distutils forms (Req 3.2, 3.3, 4.2)

# Each form below is a `distutils` usage in setup.py that the IMPORT_MAP does not
# cover, so the rule must refuse: no change, empty changed list, and setup.py left
# byte-for-byte identical.
_UNMAPPED_SETUP_PY_FORMS = {
    "import_distutils": "import distutils\n",
    "from_distutils_import_core": "from distutils import core\n",
    "from_distutils_command_build_ext": (
        "from distutils.command.build_ext import build_ext\n"
    ),
    "call_site_distutils_core_setup": (
        "import distutils.core\n"
        "\n"
        'distutils.core.setup(name="x")\n'
    ),
}


@pytest.mark.parametrize(
    "form",
    list(_UNMAPPED_SETUP_PY_FORMS.values()),
    ids=list(_UNMAPPED_SETUP_PY_FORMS.keys()),
)
def test_refuse_unmapped_setup_py_form(tmp_path, form):
    # Req 3.2 / 3.3 / 4.2: an unmapped `distutils` form in setup.py matches no
    # IMPORT_MAP pattern, so the rule takes the Refuse_Path — no change, empty
    # changed list, and setup.py preserved byte-for-byte.
    original = form
    src = tree(tmp_path, {"setup.py": original})
    changed = R009.apply(src)
    assert changed == []
    assert src.read("setup.py") == original

# --- task 6.2: non-setup.py distutils use and missing setup.py (Req 3.1, 3.3, 4.2)

def test_nonsetup_distutils_import_left_unchanged_no_setup_py(tmp_path):
    # Req 3.1 / 4.2: a mapped-looking distutils import that lives in a file other
    # than setup.py is never iterated — the rule only ever touches setup.py. With
    # no setup.py present, apply makes no change and reports an empty changed list,
    # and the sibling module is left byte-for-byte unchanged.
    module = "from distutils.core import setup\n\n\nsetup(name='mypkg')\n"
    src = tree(tmp_path, {"mypkg/build_helpers.py": module})
    changed = R009.apply(src)
    assert changed == []
    # The non-setup.py file was never rewritten, even though its import matches a
    # mapped form.
    assert src.read("mypkg/build_helpers.py") == module


def test_nonsetup_sibling_untouched_when_setup_py_rewritten(tmp_path):
    # Req 4.2 / 3.1: when setup.py DOES contain a mapped distutils import it is
    # rewritten, but a sibling module that also contains `from distutils.core
    # import setup` is left byte-for-byte unchanged — the rule touches only
    # setup.py, never non-setup.py files, even when it does rewrite setup.py.
    setup_original = "from distutils.core import setup\n\nsetup(name='mypkg')\n"
    sibling = "from distutils.core import setup\n\n\ndef helper():\n    return setup\n"
    src = tree(
        tmp_path,
        {"setup.py": setup_original, "mypkg/__init__.py": sibling},
    )
    changed = R009.apply(src)
    assert changed == ["setup.py"]
    # setup.py was rewritten to the setuptools equivalent.
    assert src.read("setup.py") == setup_original.replace(
        "from distutils.core import setup\n",
        "from setuptools import setup\n",
    )
    # The sibling module keeps its distutils import byte-for-byte.
    assert src.read("mypkg/__init__.py") == sibling


def test_missing_setup_py_refuses_cleanly(tmp_path):
    # Req 3.3 / 4.2: with no setup.py in the tree at all (only some other file),
    # the rule refuses cleanly — it makes no change and returns an empty changed
    # list — rather than guessing or erroring.
    other = "VERSION = '1.0.0'\n"
    src = tree(tmp_path, {"mypkg/_version.py": other})
    changed = R009.apply(src)
    assert changed == []
    assert src.exists("setup.py") is False
    assert src.read("mypkg/_version.py") == other

# --- task 7: policy edges (guard + is_test + unchanged reporting) -------------
#
# These tests cover the migration-policy boundary (Req 5.1, 5.2) and the
# unchanged-reporting / narrow-scope guarantees (Req 4.1, 4.2). The guard that
# protects a revived package's tests lives in engine/guard.py and raises
# GuardViolation on any write to a test path; setup.py is non-test build source
# whose guarded write succeeds (mirroring the r006 tests' convention).

from engine.guard import GuardViolation


@pytest.mark.parametrize(
    "test_path",
    ["tests/test_app.py", "conftest.py", "test/test_money.py", "money_test.py"],
)
def test_policy_guard_refuses_direct_write_to_test_path(tmp_path, test_path):
    # Req 5.1: a direct write to a test path is refused by the guard. The path is
    # a test path per SourceTree.is_test, and SourceTree.write raises rather than
    # ever touching a frozen test file.
    src = tree(tmp_path, {"setup.py": "from setuptools import setup\n"})
    assert src.is_test(test_path) is True
    with pytest.raises(GuardViolation):
        src.write(test_path, "# tampered\n")


def test_policy_guard_allows_write_to_setup_py_as_build_source(tmp_path):
    # Req 5.2: setup.py is non-test build source, so its guarded write succeeds.
    src = tree(tmp_path, {"setup.py": "from distutils.core import setup\n"})
    assert src.is_test("setup.py") is False
    old = src.write("setup.py", "from setuptools import setup\n")
    assert old == "from distutils.core import setup\n"
    assert src.read("setup.py") == "from setuptools import setup\n"


def test_policy_is_test_file_skipped_while_setup_py_rewritten(tmp_path):
    # Req 5.1 / 2.4: with a correctly-rewritable setup.py AND a sibling test file,
    # apply rewrites only setup.py (returns exactly ["setup.py"]) and never reads
    # or writes the test file, which stays byte-for-byte unchanged.
    setup_original = "from distutils.core import setup\n\nsetup(name='pkg')\n"
    test_file = (
        "from distutils.core import setup\n\n\n"
        "def test_smoke():\n    assert setup is not None\n"
    )
    src = tree(
        tmp_path,
        {"setup.py": setup_original, "tests/test_pkg.py": test_file},
    )
    changed = R009.apply(src)
    assert changed == ["setup.py"]
    assert src.read("setup.py") == setup_original.replace(
        "from distutils.core import setup\n",
        "from setuptools import setup\n",
    )
    # The test file is the frozen acceptance oracle: untouched byte-for-byte.
    assert src.read("tests/test_pkg.py") == test_file


def test_policy_unchanged_setup_py_reported_as_unchanged(tmp_path):
    # Req 4.2 / 4.1: a setup.py with NO distutils import at all matches no mapped
    # form, so apply returns [] and leaves the file byte-for-byte unchanged (only
    # mapped import lines are ever rewritten).
    setup_original = (
        "from setuptools import setup\n"
        "\n"
        "setup(\n"
        "    name='pkg',\n"
        "    version='2.0.0',\n"
        ")\n"
    )
    src = tree(tmp_path, {"setup.py": setup_original})
    changed = R009.apply(src)
    assert changed == []
    assert src.read("setup.py") == setup_original


# --- task 7: end-to-end anchor modeling the money package ---------------------
#
# The money package's setup.py imports from distutils and is revived by r009; its
# own frozen test suite is the untouched acceptance oracle. This is an engine-side
# unit test modeling money's shape (not a download of the real package).

def test_money_end_to_end_rewrites_only_setup_py(tmp_path):
    # Req 4.1 / 4.2 / 5.1 / 5.2: a realistic money setup.py importing from
    # distutils is rewritten to the setuptools equivalent (only the import line
    # changes, every other line is preserved), apply returns ["setup.py"], and
    # money's frozen test file is left byte-for-byte unchanged.
    setup_original = (
        "#!/usr/bin/env python\n"
        "from distutils.core import setup\n"
        "\n"
        "setup(\n"
        "    name='money',\n"
        "    version='1.3.0',\n"
        "    description='Python Money Class',\n"
        "    packages=['money'],\n"
        "    author='Carlos Palol',\n"
        ")\n"
    )
    money_test = (
        "import unittest\n"
        "\n"
        "from money import Money\n"
        "\n"
        "\n"
        "class TestMoney(unittest.TestCase):\n"
        "    def test_amount(self):\n"
        "        self.assertEqual(Money('1').amount, 1)\n"
    )
    src = tree(
        tmp_path,
        {
            "setup.py": setup_original,
            "money/__init__.py": "class Money:\n    pass\n",
            "tests/test_money.py": money_test,
        },
    )
    changed = R009.apply(src)
    assert changed == ["setup.py"]

    expected = setup_original.replace(
        "from distutils.core import setup\n",
        "from setuptools import setup\n",
    )
    out = src.read("setup.py")
    assert out == expected
    # Only the import line (index 1) differs; all other lines are preserved.
    orig_lines = setup_original.splitlines()
    out_lines = out.splitlines()
    assert len(orig_lines) == len(out_lines)
    for i, (o, n) in enumerate(zip(orig_lines, out_lines)):
        if i == 1:
            assert o == "from distutils.core import setup"
            assert n == "from setuptools import setup"
        else:
            assert o == n
    # money's frozen test suite is the untouched acceptance oracle.
    assert src.read("tests/test_money.py") == money_test
