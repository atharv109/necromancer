"""Generator tests: bare public calls with literal arguments only.

Covers c001 Property 1 (generated scripts are bare public literal calls) and
Property 2 (generator output is always accepted by the validator). No Docker:
the generator is driven with supplied ApiTargets, so container discovery is not
exercised here.
"""
from __future__ import annotations

import ast

from hypothesis import given, settings
from hypothesis import strategies as st

from engine.behavior import callscript
from engine.behavior.callscript import ApiTarget, generate
from engine.behavior.validator import validate_or_raise

MODULE = "pkg"


def _targets_from(names_arities):
    out = []
    for name, arity in names_arities:
        kinds = tuple("POSITIONAL_OR_KEYWORD" for _ in range(arity))
        out.append(ApiTarget(qualname=name, arity=arity, param_kinds=kinds))
    return out


import keyword as _kw

_name = st.from_regex(r"[a-z][a-z0-9_]{0,8}", fullmatch=True).filter(
    lambda s: not _kw.iskeyword(s))
_qualname = st.one_of(
    _name,
    st.tuples(_name, _name).map(lambda t: f"{t[0].capitalize()}.{t[1]}"))
_targets = st.lists(
    st.tuples(_qualname, st.integers(min_value=0, max_value=5)),
    min_size=0, max_size=12)


# Feature: c001-behavior-match, Property 1: Generated scripts are bare public calls with literal arguments only
# Validates: Requirements 1.1, 1.2, 1.3, 1.4
@settings(max_examples=100)
@given(_targets)
def test_generated_scripts_are_bare_literal_calls(names_arities):
    targets = _targets_from(names_arities)
    script = generate(None, {}, targets=targets, module_name=MODULE)
    tree = ast.parse(script.text)
    assert len(tree.body) == len(targets)
    for stmt in tree.body:
        assert isinstance(stmt, ast.Expr)
        assert isinstance(stmt.value, ast.Call)
        # callee root is the module name
        func = stmt.value.func
        while isinstance(func, ast.Attribute):
            func = func.value
        if isinstance(func, ast.Call):
            inner = func.func
            while isinstance(inner, ast.Attribute):
                inner = inner.value
            func = inner
        assert isinstance(func, ast.Name) and func.id == MODULE
        # every argument is a literal display (no names/attrs/calls/binops)
        for arg in stmt.value.args:
            assert isinstance(
                arg, (ast.Constant, ast.List, ast.Tuple, ast.Set, ast.Dict,
                      ast.UnaryOp))
        # no keywords, no comparisons, no assertions anywhere
    for node in ast.walk(tree):
        assert not isinstance(node, (ast.Compare, ast.Assert))


# Feature: c001-behavior-match, Property 2: Generator output is always accepted by the validator
# Validates: Requirements 1.3, 2.2
@settings(max_examples=100)
@given(_targets)
def test_generator_output_accepted_by_validator(names_arities):
    targets = _targets_from(names_arities)
    script = generate(None, {}, targets=targets, module_name=MODULE)
    validate_or_raise(script.text, {MODULE})


def test_underscore_names_absent_is_the_discovery_filter():
    # The generator renders whatever targets it is given; discovery (public_api)
    # is what drops underscore names. Here we confirm the rendered call always
    # targets the module's public surface, never a dunder/underscore root.
    targets = _targets_from([("slugify", 1), ("Parser.parse", 1)])
    script = generate(None, {}, targets=targets, module_name=MODULE)
    for line in script.text.splitlines():
        assert line.startswith(MODULE + ".")
        assert "._" not in line


def test_module_name_derived_from_pkg_info():
    name = callscript._module_name_from_pkg_info(
        {"info": {"name": "Flask-Cache"}})
    assert name == "flask_cache"
