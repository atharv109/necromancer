"""Acceptance tests for the r012 configparser migration rule."""

import ast
import inspect

import pytest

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
