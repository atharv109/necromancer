"""Validator tests: forbidden constructs rejected loudly, never executed.

Covers c001 Property 3 (any injected forbidden construct is rejected) plus the
Req 2.1 example that the validator never executes the script.
"""
from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from engine.behavior.validator import CallScriptRejected, validate_or_raise

PUBLIC = {"pkg"}


def _valid_script(n):
    return "\n".join(f'pkg.f{i}({i}, "x")' for i in range(n)) + "\n"


def test_accepts_bare_public_literal_calls():
    validate_or_raise(_valid_script(3), PUBLIC)
    validate_or_raise('pkg.f(-1, [1, 2], {"k": "v"}, None, True)\n', PUBLIC)
    validate_or_raise("pkg.Klass().method(0)\n", PUBLIC)


def test_rejects_non_literal_argument():
    with pytest.raises(CallScriptRejected):
        validate_or_raise("pkg.f(x)\n", PUBLIC)
    with pytest.raises(CallScriptRejected):
        validate_or_raise("pkg.f(1 + 2)\n", PUBLIC)
    with pytest.raises(CallScriptRejected):
        validate_or_raise("pkg.f(other())\n", PUBLIC)


def test_rejects_call_on_non_public_name():
    with pytest.raises(CallScriptRejected):
        validate_or_raise("other.f(1)\n", PUBLIC)


_FORBIDDEN_INJECTIONS = [
    "assert pkg.f(1)",                       # assert (2.3)
    "pkg.f(1) == 2",                         # Eq (2.4)
    "pkg.f(1) != 2",                         # NotEq
    "pkg.f(1) < 2",                          # Lt
    "pkg.f(1) <= 2",                         # LtE
    "pkg.f(1) > 2",                          # Gt
    "pkg.f(1) >= 2",                         # GtE
    "pkg.f(1) is None",                      # Is
    "pkg.f(1) is not None",                  # IsNot
    "pkg.f(1) in [1]",                       # In
    "pkg.f(1) not in [1]",                   # NotIn
    "import os",                             # os (2.6)
    "import time",                           # time
    "import random",                         # random
    "import subprocess",                     # subprocess
    "from urllib import request",            # urllib
    "pkg.f(os.getcwd())",                    # attribute ref to os
    "open('x')",                             # open builtin
]


# Feature: c001-behavior-match, Property 3: Any injected forbidden construct is rejected, loudly
# Validates: Requirements 2.3, 2.4, 2.5, 2.6, 2.7
@settings(max_examples=100)
@given(st.integers(min_value=0, max_value=6),
       st.sampled_from(_FORBIDDEN_INJECTIONS))
def test_injected_forbidden_construct_rejected(prefix_n, injection):
    lines = [f'pkg.g{i}({i})' for i in range(prefix_n)]
    lines.append(injection)
    script = "\n".join(lines) + "\n"
    with pytest.raises(CallScriptRejected):
        validate_or_raise(script, PUBLIC)


def test_error_hiding_try_except_rejected():
    script = "try:\n    pkg.f(1)\nexcept Exception:\n    pass\n"
    with pytest.raises(CallScriptRejected):
        validate_or_raise(script, PUBLIC)


def test_try_that_reraises_still_not_a_bare_call():
    # A try/except that re-raises is not error-hiding, but a Try statement is
    # still not a bare public call, so the script is rejected either way.
    script = "try:\n    pkg.f(1)\nexcept Exception:\n    raise\n"
    with pytest.raises(CallScriptRejected):
        validate_or_raise(script, PUBLIC)


def test_validator_does_not_execute_the_script(tmp_path):
    # EXAMPLE (Req 2.1): a script whose execution would write a file or raise is
    # validated/rejected with no such effect -- the validator only parses.
    sentinel = tmp_path / "written.txt"
    script = f'open({str(sentinel)!r}, "w")\n'
    with pytest.raises(CallScriptRejected):
        validate_or_raise(script, PUBLIC)
    assert not sentinel.exists()
    # And a script whose execution would raise ZeroDivisionError is only parsed:
    with pytest.raises(CallScriptRejected):
        validate_or_raise("pkg.f(1) < (1 / 0)\n", PUBLIC)
