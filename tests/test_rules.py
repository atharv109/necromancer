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


# ===========================================================================
# r010-missing-dependency
#
# One coherent block covering tasks 7.1-7.5 and 9.3. R10 is bound once above
# (next to R1..R5); every behavior below is asserted exactly once, matching the
# implemented rule in engine/rules/r010-missing-dependency.py. These are
# Necromancer's OWN engine tests (normal code), not a revived package's frozen
# suite.
# ===========================================================================


# --- task 7.1: matches() and the MODULE_TO_DIST table ----------------------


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


def test_r010_module_to_dist_table_has_exactly_nine_entries():
    # Single source of truth: the eight starting entries PLUS the ninth
    # `distutils` -> `setuptools` entry added in task 10. Includes the
    # deliberately differing import-name -> distribution mappings nose->pynose,
    # yaml->PyYAML, dateutil->python-dateutil (Req 2.1, 2.2, 2.3).
    assert R10.MODULE_TO_DIST == {
        "mock": "mock",
        "six": "six",
        "nose": "pynose",
        "yaml": "PyYAML",
        "dateutil": "python-dateutil",
        "simplejson": "simplejson",
        "lxml": "lxml",
        "requests": "requests",
        "distutils": "setuptools",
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


# --- task 7.2: source-import install_requires edits across metadata formats --


def test_r010_appends_to_setup_py_preserving_entries(tmp_path):
    # setup.py inline list literal: the mapped distribution is appended, every
    # existing argument is preserved, only the list region changes, and setup.py
    # is reported changed (Req 3.1, 3.2, 3.4, 7.1).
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
    assert "name='x'" in new  # non-dependency arguments untouched


def test_r010_appends_to_setup_cfg_block(tmp_path):
    # setup.cfg [options] install_requires block: the mapped distribution is
    # appended as a new indented continuation line, existing entries and the
    # [metadata] section preserved, setup.cfg reported changed (Req 3.1-3.4, 7.1).
    cfg = "[metadata]\nname = x\n\n[options]\ninstall_requires =\n    six\n"
    t = tree(tmp_path, {"setup.cfg": cfg, "pkg/mod.py": "import dateutil.parser\n"})
    ctx = {"first_error": "ModuleNotFoundError: No module named 'dateutil.parser'",
           "owner_file": "pkg/mod.py"}
    assert R10.apply(t, ctx) == ["setup.cfg"]
    new = t.read("setup.cfg")
    assert "    six\n" in new and "    python-dateutil\n" in new
    assert "[metadata]" in new and "name = x" in new  # other region untouched


def test_r010_appends_to_pyproject_dependencies(tmp_path):
    # pyproject.toml [project] dependencies array: the mapped distribution is
    # appended, the existing entry preserved, pyproject.toml reported changed
    # (Req 3.1-3.4, 7.1).
    pyproject = '[project]\ndependencies = ["six"]\n'
    t = tree(tmp_path, {"pyproject.toml": pyproject, "pkg/mod.py": "import yaml\n"})
    ctx = {"first_error": "ModuleNotFoundError: No module named 'yaml'",
           "owner_file": "pkg/mod.py"}
    assert R10.apply(t, ctx) == ["pyproject.toml"]
    new = t.read("pyproject.toml")
    assert '"PyYAML"' in new and '"six"' in new
    assert "[project]" in new  # table header untouched


def test_r010_dedupes_distribution_present(tmp_path):
    # Dedupe by distribution NAME ignoring a version specifier (PyYAML>=5 already
    # declared): no change, file byte-for-byte unchanged, nothing reported
    # (Req 3.3, 7.2).
    setup = "setup(name='x', install_requires=['PyYAML>=5'])\n"
    t = tree(tmp_path, {"setup.py": setup, "pkg/mod.py": "import yaml\n"})
    ctx = {"first_error": "ModuleNotFoundError: No module named 'yaml'",
           "owner_file": "pkg/mod.py"}
    assert R10.apply(t, ctx) == []
    assert t.read("setup.py") == setup  # byte-for-byte unchanged


# --- task 7.3: test-import outcome (Test_Dependency via the ctx channel) -----


def test_r010_test_import_changes_no_file(tmp_path):
    # A test-file import appends the mapped distribution to the drained-request
    # channel ctx["test_dependencies"], returns an empty changed list, writes no
    # package file (no setup.py created / install_requires untouched), and leaves
    # the test file byte-for-byte unchanged (Req 4.1, 4.2, 4.3, 4.4, 6.2, 7.3).
    files = {"tests/test_app.py": "import six\n", "pkg/ok.py": "x = 1\n"}
    t = tree(tmp_path, files)
    ctx = {"first_error": "ModuleNotFoundError: No module named 'six'",
           "owner_file": "tests/test_app.py"}
    assert R10.apply(t, ctx) == []  # no package file edited
    assert ctx["test_dependencies"] == ["six"]  # request on the ctx channel
    assert t.read("tests/test_app.py") == files["tests/test_app.py"]  # unchanged
    assert not t.exists("setup.py")  # nothing added to install_requires


# --- task 7.4: Refuse_Path and scope/policy ---------------------------------


def test_r010_refuses_unmapped_module_even_when_forced(tmp_path):
    # Unmapped top-level module (numpy): matches is False, and even if apply is
    # forced it makes no change -- empty changed list, byte-identical files, no
    # synthesized distribution name (Req 5.1, 5.2, 5.3).
    assert not R10.matches("ModuleNotFoundError: No module named 'numpy'")
    setup = "setup(name='x', install_requires=['six'])\n"
    t = tree(tmp_path, {"setup.py": setup, "pkg/mod.py": "import numpy\n"})
    ctx = {"first_error": "ModuleNotFoundError: No module named 'numpy'",
           "owner_file": "pkg/mod.py"}
    assert R10.apply(t, ctx) == []
    assert t.read("setup.py") == setup  # unchanged, no synthesized name
    assert "numpy" not in t.read("setup.py")


def test_r010_refuses_when_nothing_editable(tmp_path):
    # A source import with metadata that has no editable dependency list, no
    # computed requirements file, and no setup() call to insert into: the rule
    # refuses -- empty changed list, files byte-identical (Req 5.1-5.3, 5.5).
    # pyproject.toml here declares dependencies dynamically (no `[ ... ]` array
    # the rule can narrowly locate) and there is no setup.py, so neither the
    # inline-list, computed-requirements, nor setup()-insertion path can fire.
    pyproject = '[project]\nname = "x"\ndynamic = ["dependencies"]\n'
    t = tree(tmp_path, {"pyproject.toml": pyproject, "pkg/mod.py": "import yaml\n"})
    ctx = {"first_error": "ModuleNotFoundError: No module named 'yaml'",
           "owner_file": "pkg/mod.py"}
    assert R10.apply(t, ctx) == []
    assert t.read("pyproject.toml") == pyproject  # byte-identical


def test_r010_preserves_unrelated_metadata_lines(tmp_path):
    # Unrelated metadata lines (classifiers, other keys) are preserved exactly;
    # only the dependency-list region changes (Req 7.1).
    setup = ("setup(\n"
             "    name='x',\n"
             "    classifiers=['License :: OSI Approved'],\n"
             "    install_requires=['six'],\n"
             "    python_requires='>=3.8',\n"
             ")\n")
    t = tree(tmp_path, {"setup.py": setup, "pkg/mod.py": "import yaml\n"})
    ctx = {"first_error": "ModuleNotFoundError: No module named 'yaml'",
           "owner_file": "pkg/mod.py"}
    assert R10.apply(t, ctx) == ["setup.py"]
    new = t.read("setup.py")
    assert "classifiers=['License :: OSI Approved']" in new  # unrelated line kept
    assert "python_requires='>=3.8'" in new
    assert '"PyYAML"' in new and "'six'" in new


def test_r010_guard_blocks_test_write_but_allows_build_metadata(tmp_path):
    # The policy guard refuses a direct write to a test path (GuardViolation),
    # while build metadata is non-test build source whose guarded write succeeds:
    # a package-source import of a mapped module edits setup.py (Req 6.1, 6.3).
    t = tree(tmp_path, {"setup.py": "setup(name='x', install_requires=[])\n",
                        "pkg/mod.py": "import requests\n",
                        "tests/test_x.py": "pass\n"})
    with pytest.raises(GuardViolation):
        t.write("tests/test_x.py", "evil = True\n")  # test path never written
    ctx = {"first_error": "ModuleNotFoundError: No module named 'requests'",
           "owner_file": "pkg/mod.py"}
    assert R10.apply(t, ctx) == ["setup.py"]  # build metadata write succeeds
    assert '"requests"' in t.read("setup.py")


# --- task 9.3: file-aware distutils split with r009 -------------------------


def test_r010_distutils_claim_is_owner_aware(tmp_path):
    # The distutils entry is file-aware (shared `No module named 'distutils'`
    # error with r009). Package source -> r010 claims it; setup.py root ->
    # r009's side (False); a test file -> False on the source path; owner
    # unknown (None) -> preserve the pre-split claim (True) (Req 8.1-8.4).
    err = "ModuleNotFoundError: No module named 'distutils'"
    assert R10.matches(err, owner_file="src/pkg.py") is True   # package source
    assert R10.matches(err, owner_file="setup.py") is False    # r009's side
    assert R10.matches(err, owner_file="tests/test_x.py") is False  # test file
    assert R10.matches(err, owner_file=None) is True           # pre-split claim


def test_r010_nondistutils_entries_ignore_owner_file():
    # The eight non-distutils entries decide purely by table membership; the
    # optional owner_file is ignored, so every owner form gives the same result
    # (Req 8.1).
    err = "ModuleNotFoundError: No module named 'yaml'"
    assert R10.matches(err, owner_file="setup.py") is True
    assert R10.matches(err, owner_file="tests/test_x.py") is True
    assert R10.matches(err, owner_file=None) is True


# --- task 12: computed-from-requirements-file path --------------------------


def test_r010_appends_to_computed_requirements_file(tmp_path):
    # setup.py computes install_requires from a LITERAL requirements.txt that
    # EXISTS: the mapped distribution is appended to that file, one per line,
    # existing lines preserved, and the requirements file is reported as changed
    # (Req 9.1, 9.2, 7.1).
    setup = ("from setuptools import setup\n"
             "setup(name='x',\n"
             "      install_requires=open('requirements.txt').read().splitlines())\n")
    reqs = "six\nrequests>=2\n"
    t = tree(tmp_path, {"setup.py": setup,
                        "requirements.txt": reqs,
                        "pkg/mod.py": "import yaml\n"})
    t.checksums()
    ctx = {"first_error": "ModuleNotFoundError: No module named 'yaml'",
           "owner_file": "pkg/mod.py"}
    assert R10.apply(t, ctx) == ["requirements.txt"]
    new = t.read("requirements.txt")
    assert new == "six\nrequests>=2\nPyYAML\n"  # mapped value, one per line
    assert t.read("setup.py") == setup  # setup.py left exactly as it was


def test_r010_requirements_file_dedupe_leaves_file_unchanged(tmp_path):
    # The distribution is already a line in requirements.txt (with a version
    # specifier, compared by name case-insensitively): no change, file is
    # byte-for-byte unchanged (Req 9.2).
    setup = ("from setuptools import setup\n"
             "setup(name='x',\n"
             "      install_requires=open('requirements.txt').read().splitlines())\n")
    reqs = "six\nPyYAML>=5\n"
    t = tree(tmp_path, {"setup.py": setup,
                        "requirements.txt": reqs,
                        "pkg/mod.py": "import yaml\n"})
    ctx = {"first_error": "ModuleNotFoundError: No module named 'yaml'",
           "owner_file": "pkg/mod.py"}
    assert R10.apply(t, ctx) == []
    assert t.read("requirements.txt") == reqs  # byte-for-byte unchanged


def test_r010_refuses_nonliteral_requirements_filename(tmp_path):
    # install_requires is computed from a filename held in a VARIABLE, not a
    # literal: the rule refuses, makes no change, and reports nothing changed
    # (Req 9.3, 5.5). It never executes the code to learn the filename.
    setup = ("from setuptools import setup\n"
             "REQ_FILE = 'requirements.txt'\n"
             "setup(name='x',\n"
             "      install_requires=open(REQ_FILE).read().splitlines())\n")
    reqs = "six\n"
    t = tree(tmp_path, {"setup.py": setup,
                        "requirements.txt": reqs,
                        "pkg/mod.py": "import yaml\n"})
    ctx = {"first_error": "ModuleNotFoundError: No module named 'yaml'",
           "owner_file": "pkg/mod.py"}
    assert R10.apply(t, ctx) == []
    assert t.read("requirements.txt") == reqs  # unchanged
    assert t.read("setup.py") == setup  # unchanged


def test_r010_refuses_missing_requirements_file(tmp_path):
    # setup.py references a literal 'requirements.txt' but no such file exists in
    # the source tree: the rule refuses rather than create or guess one
    # (Req 9.3).
    setup = ("from setuptools import setup\n"
             "setup(name='x',\n"
             "      install_requires=open('requirements.txt').read().splitlines())\n")
    t = tree(tmp_path, {"setup.py": setup,
                        "pkg/mod.py": "import yaml\n"})
    ctx = {"first_error": "ModuleNotFoundError: No module named 'yaml'",
           "owner_file": "pkg/mod.py"}
    assert R10.apply(t, ctx) == []
    assert not t.exists("requirements.txt")  # nothing created
    assert t.read("setup.py") == setup  # unchanged


# --- r010-missing-dependency (Req 9.4: install_requires=<variable>) ---------


def test_r010_variable_assigned_list_literal_appended(tmp_path):
    # pytoshop shape: install_requires=requirements, where `requirements` is a
    # module-level list literal. The mapped distribution is appended to THAT list
    # literal, existing entries preserved, and setup.py is reported as changed.
    setup = ("from setuptools import setup\n"
             "requirements = [\n"
             "    'cython',\n"
             "]\n"
             "setup(name='x',\n"
             "      install_requires=requirements)\n")
    t = tree(tmp_path, {"setup.py": setup, "pkg/mod.py": "import yaml\n"})
    ctx = {"first_error": "ModuleNotFoundError: No module named 'yaml'",
           "owner_file": "pkg/mod.py"}
    assert R10.apply(t, ctx) == ["setup.py"]
    new = t.read("setup.py")
    assert "'cython'" in new  # existing entry preserved
    assert '"PyYAML"' in new  # mapped value appended into the list literal
    # the install_requires=requirements wiring is untouched
    assert "install_requires=requirements" in new


def test_r010_variable_list_literal_dedupe_leaves_unchanged(tmp_path):
    # The variable's list literal already declares the mapped distribution (by
    # name, ignoring version): no change, byte-for-byte unchanged.
    setup = ("from setuptools import setup\n"
             "requirements = ['cython', 'PyYAML>=5']\n"
             "setup(name='x', install_requires=requirements)\n")
    t = tree(tmp_path, {"setup.py": setup, "pkg/mod.py": "import yaml\n"})
    ctx = {"first_error": "ModuleNotFoundError: No module named 'yaml'",
           "owner_file": "pkg/mod.py"}
    assert R10.apply(t, ctx) == []
    assert t.read("setup.py") == setup


def test_r010_variable_computed_from_requirements_file(tmp_path):
    # polyglot shape: install_requires=requirements, where `requirements` is
    # computed from another variable `packages` that opens a LITERAL
    # requirements.txt. The chase follows one hop and appends to that file.
    setup = ("from setuptools import setup\n"
             "packages = set(open('requirements.txt', 'r').read().splitlines())\n"
             "requirements = filter(lambda x: 'http' not in x, packages)\n"
             "setup(name='x',\n"
             "      install_requires=requirements)\n")
    reqs = "numpy\nsix\n"
    t = tree(tmp_path, {"setup.py": setup,
                        "requirements.txt": reqs,
                        "pkg/mod.py": "import yaml\n"})
    ctx = {"first_error": "ModuleNotFoundError: No module named 'yaml'",
           "owner_file": "pkg/mod.py"}
    assert R10.apply(t, ctx) == ["requirements.txt"]
    assert t.read("requirements.txt") == "numpy\nsix\nPyYAML\n"
    assert t.read("setup.py") == setup  # setup.py untouched


def test_r010_variable_unresolvable_refuses(tmp_path):
    # install_requires=requirements where `requirements` is computed from a
    # runtime value with no literal requirements filename and no list literal:
    # the rule refuses, makes no change.
    setup = ("from setuptools import setup\n"
             "requirements = get_requirements()\n"
             "setup(name='x', install_requires=requirements)\n")
    t = tree(tmp_path, {"setup.py": setup, "pkg/mod.py": "import yaml\n"})
    ctx = {"first_error": "ModuleNotFoundError: No module named 'yaml'",
           "owner_file": "pkg/mod.py"}
    assert R10.apply(t, ctx) == []
    assert t.read("setup.py") == setup


# --- r010-missing-dependency (task 13: setup() with no install_requires) ---


def test_r010_inserts_install_requires_when_setup_has_none(tmp_path):
    # setup.py calls setup(...) with NO install_requires keyword at all and a
    # package-source importer triggers the missing module: the rule inserts a new
    # install_requires=["<dist>"] keyword argument into the setup() call, leaving
    # every other argument intact, and reports setup.py as changed
    # (Req 10.1, 10.2, 7.1).
    setup = "setup(name='x', version='1.0')\n"
    t = tree(tmp_path, {"setup.py": setup, "pkg/mod.py": "import yaml\n"})
    t.checksums()
    ctx = {"first_error": "ModuleNotFoundError: No module named 'yaml'",
           "owner_file": "pkg/mod.py"}
    assert R10.apply(t, ctx) == ["setup.py"]
    new = t.read("setup.py")
    assert 'install_requires=["PyYAML"]' in new  # mapped value, newly inserted
    assert "name='x'" in new and "version='1.0'" in new  # preserved intact


def test_r010_no_metadata_file_refuses_and_creates_nothing(tmp_path):
    # A package with NO metadata file at all (no setup.py/setup.cfg/pyproject.toml)
    # still refuses: the rule makes no change, returns an empty changed list, and
    # creates no setup.py (Req 10.3).
    t = tree(tmp_path, {"pkg/mod.py": "import yaml\n"})
    ctx = {"first_error": "ModuleNotFoundError: No module named 'yaml'",
           "owner_file": "pkg/mod.py"}
    assert R10.apply(t, ctx) == []
    assert not t.exists("setup.py")  # nothing created


# --- gap tests: distutils source path, empty setup(), owner-aware routing ---


def test_r010_distutils_source_import_declares_setuptools(tmp_path):
    # A package-source `import distutils` resolves through the table to the
    # setuptools distribution and lands in the inline install_requires list.
    setup = "from setuptools import setup\nsetup(name='x', install_requires=['six'])\n"
    t = tree(tmp_path, {"setup.py": setup, "pkg/core.py": "import distutils.version\n"})
    t.checksums()
    ctx = {"first_error": "ModuleNotFoundError: No module named 'distutils'",
           "owner_file": "pkg/core.py"}
    assert R10.apply(t, ctx) == ["setup.py"]
    new = t.read("setup.py")
    assert '"setuptools"' in new
    assert "'six'" in new
    assert t.read("pkg/core.py") == "import distutils.version\n"  # source untouched


def test_r010_inserts_install_requires_into_empty_setup_call(tmp_path):
    # `setup()` with no arguments gets the lone kwarg with no trailing comma.
    t = tree(tmp_path, {"setup.py": "from setuptools import setup\nsetup()\n",
                        "pkg/mod.py": "import six\n"})
    t.checksums()
    ctx = {"first_error": "ModuleNotFoundError: No module named 'six'",
           "owner_file": "pkg/mod.py"}
    assert R10.apply(t, ctx) == ["setup.py"]
    assert t.read("setup.py") == (
        'from setuptools import setup\nsetup(install_requires=["six"])\n')
    compile(t.read("setup.py"), "setup.py", "exec")  # still valid Python


def test_registry_routes_distutils_by_owner_file():
    # Shared `No module named 'distutils'`: owner decides, not registry order.
    from engine.rules import first_matching_rule
    err = "ModuleNotFoundError: No module named 'distutils'"
    src = first_matching_rule(err, "pkg/core.py")
    assert src is not None and src.RULE_ID == "MR-2026-010-missing-dependency"
    build = first_matching_rule(err, "setup.py")
    assert build is not None and build.RULE_ID == "MR-2026-009-distutils-setup"
