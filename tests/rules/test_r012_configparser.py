"""Acceptance tests for the r012 configparser migration rule."""

import ast
import inspect

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from engine.guard import GuardViolation, SourceTree
from engine.rules import RULES, first_matching_rule


R012 = next(r for r in RULES if r.RULE_ID == "MR-2026-012-configparser")


def tree(tmp_path, files):
    for rel, content in files.items():
        dest = tmp_path / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8", newline="")
    return SourceTree(tmp_path)


def apply_and_check(t):
    """Apply r012 and enforce that rewritten imports leave no unbound old name."""
    before = {rel: t.read(rel) for rel in t.relpaths(".py") if not t.is_test(rel)}
    changed = R012.apply(t)
    for rel in changed:
        old_tree = ast.parse(before[rel])
        new_tree = ast.parse(t.read(rel))
        rewrote_import = any(
            isinstance(node, ast.ImportFrom)
            and node.module == "configparser"
            and any(alias.name == "SafeConfigParser" for alias in node.names)
            for node in ast.walk(old_tree)
        )
        if not rewrote_import:
            continue
        bare_loads = [
            node for node in ast.walk(new_tree)
            if isinstance(node, ast.Name)
            and isinstance(node.ctx, ast.Load)
            and node.id == "SafeConfigParser"
        ]
        bound_names = {
            node.id for node in ast.walk(new_tree)
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)
        }
        bound_names.update(
            alias.asname or alias.name
            for node in ast.walk(new_tree)
            if isinstance(node, (ast.Import, ast.ImportFrom))
            for alias in node.names
        )
        assert not bare_loads or "SafeConfigParser" in bound_names
    return changed


def test_rule_metadata_and_file_aware_signature():
    assert R012.RULE_ID == "MR-2026-012-configparser"
    assert R012.TITLE == (
        "configparser.SafeConfigParser / RawConfigParser.readfp removed in "
        "Python 3.12 -> ConfigParser / read_file"
    )
    assert R012.SPEC_PATH == ".kiro/specs/r012-configparser/"
    assert list(inspect.signature(R012.matches).parameters) == [
        "error_text", "owner_file"]


@pytest.mark.parametrize("error", [
    "AttributeError: module 'configparser' has no attribute 'SafeConfigParser'",
    "ImportError: cannot import name 'SafeConfigParser' from 'configparser'",
    "AttributeError: 'ConfigParser' object has no attribute 'readfp'",
])
def test_matches_supported_removed_alias_errors(error):
    assert R012.matches(error) is True


@pytest.mark.parametrize("error", [
    "ValueError: invalid mode: 'U'",
    "ModuleNotFoundError: No module named 'imp'",
    "AttributeError: module 'configparser' has no attribute 'SafeConfigParserFoo'",
    "AttributeError: object has no attribute 'myreadfp'",
])
def test_refuses_unrelated_and_lookalike_errors(error):
    assert R012.matches(error) is False


def test_owner_gating_and_registry_selection():
    error = "AttributeError: 'ConfigParser' object has no attribute 'readfp'"
    assert R012.matches(error, "src/pkg.py") is True
    assert R012.matches(error, "setup.py") is True
    assert R012.matches(error, "tests/test_pkg.py") is False
    assert R012.matches(error, None) is True
    assert R012.matches(error) is True
    assert first_matching_rule(error, "src/pkg.py") is R012
    selected = first_matching_rule(error, "tests/test_pkg.py")
    assert selected is None or selected is not R012


def test_qualified_attribute_rewrite_preserves_surrounding_source(tmp_path):
    original = "value = configparser .  SafeConfigParser(defaults={'x': 1})  # keep\n"
    t = tree(tmp_path, {"pkg/config.py": original})
    assert apply_and_check(t) == ["pkg/config.py"]
    assert t.read("pkg/config.py") == original.replace(
        "SafeConfigParser", "ConfigParser")


@pytest.mark.parametrize("position", ["first", "middle", "last"])
def test_multi_name_import_rewrites_in_any_position_and_preserves_order(tmp_path, position):
    names = {
        "first": "SafeConfigParser as CP, RawConfigParser, DEFAULTSECT",
        "middle": "RawConfigParser, SafeConfigParser as CP, DEFAULTSECT",
        "last": "RawConfigParser, DEFAULTSECT, SafeConfigParser as CP",
    }[position]
    original = f"from configparser import {names}\n"
    t = tree(tmp_path, {"pkg/config.py": original})
    assert apply_and_check(t) == ["pkg/config.py"]
    assert t.read("pkg/config.py") == original.replace(
        "SafeConfigParser", "ConfigParser")


@pytest.mark.parametrize("names", [
    "ConfigParser, SafeConfigParser, NoOptionError",
    "SafeConfigParser, ConfigParser, NoOptionError",
    "ConfigParser, NoOptionError, SafeConfigParser",
])
def test_three_from_import_forms_bare_aliased_and_multi_name(tmp_path, names):
    """Task 7.1: the bare, aliased, and multi-name-list from-import forms.

    The bare form rewrites `SafeConfigParser` to `ConfigParser`; the aliased
    form preserves the local alias; the multi-name-list form replaces only
    `SafeConfigParser` and preserves every other imported name and list order.
    An already-present `ConfigParser` sibling keeps the order assertion
    unambiguous.
    """
    bare = "from configparser import SafeConfigParser\n"
    aliased = "from configparser import SafeConfigParser as CP\n"
    multi = f"from configparser import {names}\n"
    t = tree(tmp_path, {
        "pkg/bare.py": bare,
        "pkg/aliased.py": aliased,
        "pkg/multi.py": multi,
    })
    assert apply_and_check(t) == ["pkg/aliased.py", "pkg/bare.py", "pkg/multi.py"]
    assert t.read("pkg/bare.py") == "from configparser import ConfigParser\n"
    assert t.read("pkg/aliased.py") == "from configparser import ConfigParser as CP\n"
    assert t.read("pkg/multi.py") == multi.replace(
        "SafeConfigParser", "ConfigParser")


def test_bare_import_and_call_site_are_rewritten(tmp_path):
    original = (
        "from  configparser  import  SafeConfigParser  \n"
        "cfg = SafeConfigParser()\n"
    )
    t = tree(tmp_path, {"pkg/config.py": original})
    assert apply_and_check(t) == ["pkg/config.py"]
    assert t.read("pkg/config.py") == original.replace(
        "SafeConfigParser", "ConfigParser")


@pytest.mark.parametrize("names", [
    "SafeConfigParser, NoOptionError",
    "NoOptionError, SafeConfigParser, DEFAULTSECT as SECTION",
    "NoOptionError as Missing, SafeConfigParser",
])
def test_unaliased_multi_name_import_rewrites_bare_call_site(tmp_path, names):
    original = (
        f"from configparser import {names}\n"
        "cfg = SafeConfigParser()\n"
    )
    t = tree(tmp_path, {"pkg/config.py": original})
    assert apply_and_check(t) == ["pkg/config.py"]
    assert t.read("pkg/config.py") == original.replace(
        "SafeConfigParser", "ConfigParser")


@pytest.mark.parametrize("names", [
    "    SafeConfigParser,\n    NoOptionError as Missing,\n",
    "    NoOptionError,\n    SafeConfigParser,\n    DEFAULTSECT as SECTION,\n",
    "    NoOptionError as Missing,\n    SafeConfigParser,\n",
])
def test_parenthesized_import_rewrites_any_position_and_bare_call_site(
        tmp_path, names):
    original = (
        "from configparser import (\n"
        f"{names}"
        ")\n"
        "cfg = SafeConfigParser()\n"
    )
    t = tree(tmp_path, {"pkg/config.py": original})
    assert apply_and_check(t) == ["pkg/config.py"]
    assert t.read("pkg/config.py") == original.replace(
        "SafeConfigParser", "ConfigParser")


def test_parenthesized_aliased_import_does_not_rename_bare_name(tmp_path):
    original = (
        "from configparser import (\n"
        "    NoOptionError,\n"
        "    SafeConfigParser as Parser,\n"
        ")\n"
        "SafeConfigParser = make_parser\n"
        "cfg = SafeConfigParser()\n"
        "aliased = Parser()\n"
    )
    expected = original.replace(
        "SafeConfigParser as Parser", "ConfigParser as Parser")
    t = tree(tmp_path, {"pkg/config.py": original})
    assert apply_and_check(t) == ["pkg/config.py"]
    assert t.read("pkg/config.py") == expected


def test_aliased_import_preserves_alias_and_call_site(tmp_path):
    original = "from configparser import SafeConfigParser  as  CP  \ncfg = CP()\n"
    t = tree(tmp_path, {"pkg/config.py": original})
    assert apply_and_check(t) == ["pkg/config.py"]
    assert t.read("pkg/config.py") == original.replace(
        "SafeConfigParser", "ConfigParser")


def test_task_7_2_unaliased_rewrites_both_aliased_leaves_call_site(tmp_path):
    """Task 7.2: conditional bare-name call-site rewrite.

    Unaliased: an unaliased `from configparser import SafeConfigParser` plus a
    bare `SafeConfigParser()` call-site has BOTH the import and the call-site
    rewritten to `ConfigParser`. Aliased: `from configparser import
    SafeConfigParser as CP` with a `CP()` call-site has ONLY the import name
    rewritten; the local alias `CP` and its `CP()` call-site are left unchanged.
    """
    t = tree(tmp_path, {
        "pkg/unaliased.py": (
            "from configparser import SafeConfigParser\n"
            "cfg = SafeConfigParser()\n"
        ),
        "pkg/aliased.py": (
            "from configparser import SafeConfigParser as CP\n"
            "cfg = CP()\n"
        ),
    })
    assert apply_and_check(t) == ["pkg/aliased.py", "pkg/unaliased.py"]
    assert t.read("pkg/unaliased.py") == (
        "from configparser import ConfigParser\n"
        "cfg = ConfigParser()\n"
    )
    assert t.read("pkg/aliased.py") == (
        "from configparser import ConfigParser as CP\n"
        "cfg = CP()\n"
    )


def test_readfp_rewrite_preserves_receiver_arguments_and_spacing(tmp_path):
    original = "factory(items[0]). readfp (stream, source='x')\n"
    t = tree(tmp_path, {"pkg/config.py": original})
    assert apply_and_check(t) == ["pkg/config.py"]
    assert t.read("pkg/config.py") == original.replace("readfp", "read_file")


def test_myreadfp_lookalike_is_left_unchanged(tmp_path):
    original = "obj.myreadfp(stream, source='x')\n"
    t = tree(tmp_path, {"pkg/config.py": original})
    assert apply_and_check(t) == []
    assert t.read("pkg/config.py") == original


@pytest.mark.parametrize("source", [
    "cfg = configparser.ConfigParser()\ncfg.read_file(stream)\n",
    "cfg = configparser.RawConfigParser()\n",
    "cfg = SafeConfigParser()\n",
    "cfg = configparser.SafeConfigParserFoo()\nobj.myreadfp(stream)\n",
])
def test_refuse_path_leaves_modern_unmapped_ambiguous_and_lookalikes_unchanged(
        tmp_path, source):
    t = tree(tmp_path, {"pkg/config.py": source})
    assert apply_and_check(t) == []
    assert t.read("pkg/config.py") == source


@pytest.mark.parametrize("source", [
    # bare free name with no configparser import at all
    "cfg = SafeConfigParser()\n",
    # bare free name bound by an unrelated import, not unaliased from configparser
    "from othermod import SafeConfigParser\n"
    "cfg = SafeConfigParser()\n",
    # bare free name that is a locally defined, unrelated identifier
    "def SafeConfigParser():\n    return 1\n\ncfg = SafeConfigParser()\n",
])
def test_task_8_2_ambiguous_bare_free_name_without_unaliased_import_is_refused(
        tmp_path, source):
    """Task 8.2: an ambiguous bare `SafeConfigParser` free name is refused.

    A bare `SafeConfigParser(...)` free name in a file that did NOT import the
    name unaliased from `configparser` (there is no
    `from configparser import SafeConfigParser` line binding it) cannot be
    proven to be the removed alias, so it stays on the Refuse_Path: `apply`
    leaves the file byte-for-byte unchanged and returns an empty changed list.
    """
    t = tree(tmp_path, {"pkg/config.py": source})
    assert apply_and_check(t) == []
    assert t.read("pkg/config.py") == source


def test_task_8_1_already_correct_and_unmapped_forms_coexist_refused(tmp_path):
    """Task 8.1: already-correct and unmapped forms together are refused.

    A tree that holds already-correct `configparser.ConfigParser` / `read_file`
    code alongside an unmapped `configparser` usage the table does not cover (a
    `RawConfigParser` construction and a `defaults()` accessor) is left entirely
    on the Refuse_Path: `apply` makes no change, returns an empty changed list,
    and leaves every file byte-for-byte identical.
    """
    files = {
        "pkg/modern.py": (
            "cfg = configparser.ConfigParser()\n"
            "cfg.read_file(stream)\n"
        ),
        "pkg/unmapped.py": (
            "cfg = configparser.RawConfigParser()\n"
            "names = cfg.defaults()\n"
        ),
    }
    t = tree(tmp_path, files)
    assert apply_and_check(t) == []
    for rel, content in files.items():
        assert t.read(rel) == content


def test_tests_untouched_setup_and_all_non_test_modules_rewritten(tmp_path):
    files = {
        "setup.py": "import configparser\ncfg = configparser.SafeConfigParser()\n",
        "pkg/a.py": "parser.readfp(stream)\n",
        "pkg/b.py": "from configparser import SafeConfigParser as CP\n",
        "pkg/plain.py": "answer = 42\n",
        "tests/test_config.py": "configparser.SafeConfigParser().readfp(stream)\n",
    }
    t = tree(tmp_path, files)
    assert apply_and_check(t) == ["pkg/a.py", "pkg/b.py", "setup.py"]
    assert "ConfigParser" in t.read("setup.py")
    assert "read_file" in t.read("pkg/a.py")
    assert t.read("pkg/plain.py") == files["pkg/plain.py"]
    assert t.read("tests/test_config.py") == files["tests/test_config.py"]
    with pytest.raises(GuardViolation):
        t.write("tests/test_config.py", "tampered\n")


def test_apply_is_idempotent(tmp_path):
    t = tree(tmp_path, {"pkg/config.py": (
        "from configparser import SafeConfigParser, RawConfigParser\n"
        "cfg = SafeConfigParser()\n"
        "cfg.readfp(stream)\n"
    )})
    assert apply_and_check(t) == ["pkg/config.py"]
    once = t.read("pkg/config.py")
    assert apply_and_check(t) == []
    assert t.read("pkg/config.py") == once


def test_task_9_multi_file_scope_tests_skipped_setup_rewritten(tmp_path):
    """Task 9: policy edges, multi-file scope, and the end-to-end anchor.

    A realistic tree holds the SAME mapped alias (`SafeConfigParser`) in two
    non-test modules AND in `setup.py`, plus a `tests/` file that contains that
    same alias. Applying the rule:

    - rewrites both sibling non-test modules and `setup.py` (every rewritten
      relpath appears in the changed list), while
    - leaving the `tests/` file byte-for-byte unchanged and absent from the
      changed list -- the sibling source with the same alias is rewritten but
      the test path is skipped (Req 8.1, 8.2),
    - preserves every unrelated line in the rewritten modules exactly (Req 7.1),
    - leaves a module with no mapped alias textually unchanged and reports it as
      unchanged -- not in the changed list (Req 7.2).

    A direct guarded write to the test path still raises `GuardViolation`,
    anchoring that the policy is enforced in code, not only by the apply loop.
    """
    files = {
        "setup.py": (
            "from setuptools import setup\n"
            "import configparser\n"
            "parser = configparser.SafeConfigParser()\n"
            "setup(name='pkg', version='1.0')\n"
        ),
        "pkg/reader.py": (
            "import configparser\n"
            "\n"
            "DEFAULT_ENCODING = 'utf-8'\n"
            "\n"
            "def load(path):\n"
            "    cfg = configparser.SafeConfigParser()\n"
            "    return cfg\n"
        ),
        "pkg/writer.py": (
            "from configparser import SafeConfigParser\n"
            "\n"
            "HEADER = '# generated'\n"
            "\n"
            "def make():\n"
            "    return SafeConfigParser()\n"
        ),
        "pkg/plain.py": (
            "VERSION = '1.0'\n"
            "\n"
            "def greet(name):\n"
            "    return 'hi ' + name\n"
        ),
        "tests/test_config.py": (
            "import configparser\n"
            "\n"
            "def test_parser():\n"
            "    assert configparser.SafeConfigParser() is not None\n"
        ),
    }
    t = tree(tmp_path, files)

    changed = apply_and_check(t)

    # Every rewritten non-test relpath is present; no test file is.
    assert changed == ["pkg/reader.py", "pkg/writer.py", "setup.py"]

    # The same mapped alias is rewritten in both sibling modules and setup.py.
    assert "configparser.ConfigParser()" in t.read("setup.py")
    assert "configparser.ConfigParser()" in t.read("pkg/reader.py")
    assert t.read("pkg/writer.py") == (
        "from configparser import ConfigParser\n"
        "\n"
        "HEADER = '# generated'\n"
        "\n"
        "def make():\n"
        "    return ConfigParser()\n"
    )

    # Unrelated lines in the rewritten modules are preserved exactly.
    assert "DEFAULT_ENCODING = 'utf-8'" in t.read("pkg/reader.py")
    assert "setup(name='pkg', version='1.0')" in t.read("setup.py")

    # A module with no mapped alias is textually unchanged and unreported.
    assert "pkg/plain.py" not in changed
    assert t.read("pkg/plain.py") == files["pkg/plain.py"]

    # The test file -- holding the same mapped alias -- is byte-for-byte untouched.
    assert t.read("tests/test_config.py") == files["tests/test_config.py"]

    # The policy is enforced in code: a direct guarded write to a test path fails.
    with pytest.raises(GuardViolation):
        t.write("tests/test_config.py", "tampered\n")


# ---------------------------------------------------------------------------
# Property 1: Rewriting is idempotent
# ---------------------------------------------------------------------------

# Candidate lines drawn from the full space r012 reasons about: mapped forms
# (qualified attribute, the three from-import shapes, bare call-site, readfp),
# already-correct modern forms, unmapped configparser usages, and plain
# unrelated lines. A random mix of these composes each generated module.
_LINE = st.sampled_from(
    [
        # Mapped: qualified attribute form (row 4).
        "cfg = configparser.SafeConfigParser()\n",
        # Mapped: the three from-import shapes (rows 1-3).
        "from configparser import SafeConfigParser\n",
        "from configparser import SafeConfigParser as CP\n",
        "from configparser import RawConfigParser, SafeConfigParser, NoOptionError\n",
        # Mapped: readfp method-call (row 5).
        "parser.readfp(stream)\n",
        # Bare call-site of the unaliased import (conditional row-3 rewrite).
        "cfg = SafeConfigParser()\n",
        "obj = CP()\n",
        # Already-correct modern forms -- must stay on the Refuse_Path.
        "cfg = configparser.ConfigParser()\n",
        "cfg.read_file(stream)\n",
        # Unmapped configparser usages the table does not cover.
        "cfg = configparser.RawConfigParser()\n",
        "names = cfg.defaults()\n",
        # Lookalikes that must never be touched.
        "x = configparser.SafeConfigParserFoo()\n",
        "obj.myreadfp(stream)\n",
        # Plain unrelated lines.
        "answer = 42\n",
        "import os\n",
        "\n",
    ]
)

_MODULE = st.lists(_LINE, min_size=1, max_size=12).map("".join)


# Feature: r012-configparser, Property 1: Rewriting is idempotent
# Validates: Requirements 5.1, 5.2, 7.2
@settings(
    max_examples=100,
    # Each example writes real files through a SourceTree over a temp dir;
    # per-example disk I/O time is variable (especially on OneDrive-backed
    # workspaces) and is not what idempotence measures, so disable the
    # per-example deadline to prevent a timing-only flake.
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(sources=st.lists(_MODULE, min_size=1, max_size=4))
def test_rewriting_is_idempotent(tmp_path_factory, sources):
    """Feature: r012-configparser, Property 1: Rewriting is idempotent.

    For a tree whose non-test modules hold a random mix of mapped and unmapped
    ``configparser`` forms, applying the rule twice equals applying it once:
    the modern ``ConfigParser`` / ``read_file`` names contain no further mapped
    alias, so after the first ``apply`` every file is at a fixed point. The
    second ``apply`` must therefore produce byte-identical files and report an
    empty changed list.

    Validates: Requirements 5.1, 5.2, 7.2
    """
    root = tmp_path_factory.mktemp("tree")
    files = {f"pkg/mod_{i}.py": src for i, src in enumerate(sources)}
    t = tree(root, files)

    # First pass: reach the fixed point and snapshot every non-test file.
    R012.apply(t)
    after_first = {rel: t.read(rel) for rel in files}

    # Second pass: nothing mapped remains, so no file changes and the changed
    # list is empty.
    changed_second = R012.apply(t)
    assert changed_second == []
    for rel, text in after_first.items():
        assert t.read(rel) == text


# ---------------------------------------------------------------------------
# Property 2: Test files are never modified
# ---------------------------------------------------------------------------

# Relative test-file paths that ``SourceTree.is_test`` classifies as tests:
# a file under a tests/ or test/ directory, a test_*.py basename, a *_test.py
# basename, and a conftest.py. Each is paired with a distinct parent directory
# so a generated set of them never collides on the same relpath.
_TEST_PATH = st.sampled_from(
    [
        "tests/test_config.py",
        "test/config_test.py",
        "tests/conftest.py",
        "src/test_reader.py",
        "pkg/parser_test.py",
    ]
)


def _cycle(items, n):
    """Yield ``n`` items by cycling through ``items`` (which is non-empty)."""
    for i in range(n):
        yield items[i % len(items)]


# Feature: r012-configparser, Property 2: Test files are never modified
# Validates: Requirements 8.1
@settings(
    max_examples=100,
    # Each example writes real files through a SourceTree over a temp dir;
    # per-example disk I/O time is variable (especially on OneDrive-backed
    # workspaces) and is not what this property measures, so disable the
    # per-example deadline to prevent a timing-only flake.
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(
    test_paths=st.lists(_TEST_PATH, min_size=1, max_size=5, unique=True),
    test_sources=st.lists(_MODULE, min_size=1),
    sibling_sources=st.lists(_MODULE),
)
def test_test_files_are_never_modified(
        tmp_path_factory, test_paths, test_sources, sibling_sources):
    """Feature: r012-configparser, Property 2: Test files are never modified.

    For a tree whose test files (every path ``SourceTree.is_test`` classifies
    as a test) hold a random mix of mapped and unmapped ``configparser`` forms,
    optionally alongside non-test sibling source that the rule is free to
    rewrite, ``apply`` never adds a test path to the changed list and leaves
    every ``is_test`` file byte-for-byte unchanged.

    Validates: Requirements 8.1
    """
    root = tmp_path_factory.mktemp("tree")

    # Each test file gets mapped-alias content so the rule would rewrite it if
    # the policy guard did not skip test files.
    files = {}
    for rel, src in zip(test_paths, _cycle(test_sources, len(test_paths))):
        files[rel] = src
    # Non-test sibling source so the changed-list assertion is meaningful: the
    # rule has real work to do while still leaving every test file untouched.
    for i, src in enumerate(sibling_sources):
        files[f"pkg/mod_{i}.py"] = src

    t = tree(root, files)
    before = {rel: t.read(rel) for rel in test_paths}

    changed = R012.apply(t)

    # No test path is ever reported as changed.
    assert all(not t.is_test(rel) for rel in changed)
    assert all(rel not in changed for rel in test_paths)

    # Every is_test file is byte-for-byte identical to before the rewrite.
    for rel in test_paths:
        assert t.is_test(rel)
        assert t.read(rel) == before[rel]
