"""Counting and literal-extraction tests for ``engine.modernize.analysis``.

Covers task 3.2 of the t001-test-modernizer spec:

* a property test for the *counting* side of Property 3 — that a legitimate
  modernization preserves both ``test_function_count`` and
  ``assert_call_count`` across a test-file set (Requirements 3.3, 7.1, 7.4);
* example tests for ``expected_literals`` literal extraction, including
  non-ASCII strings and nested list/tuple/set/dict literals (Requirements
  7.1, 8.1).

The counting-side property drives the three pure, host-only transforms
(``AliasRename``, ``MovedImport``, ``OpenMode``) over generated modules. These
are exactly the "legitimate modernizations" that run on the host; the
container-backed ``TwoToThree`` is excluded here because it needs Docker (it is
covered by the integration tests), and the point of this property is that the
*analysis helpers' counts* are stable under a pure rename/normalization.
"""
from __future__ import annotations

from collections import Counter

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

# Import the module rather than its names: ``analysis.test_function_count`` is
# a public helper whose name begins with ``test_``, so importing it as a bare
# name at module scope would make pytest collect it as a (fixture-less) test.
# Referencing it through the module keeps it out of this module's namespace.
from engine.modernize import analysis
from engine.modernize.analysis import expected_literals
from engine.modernize.alias_table import ALIAS_TABLE
from engine.modernize.transforms import AliasRename, MovedImport, OpenMode


# --- generators for valid Python 3.13 test modules --------------------------

# The removed unittest aliases and their modern targets: a generated assertion
# call may use either, and renaming an alias to its target is a legitimate
# modernization that must not change the assert count.
_ASSERT_METHODS: tuple[str, ...] = tuple(ALIAS_TABLE) + tuple(
    set(ALIAS_TABLE.values())
)

# A few collections ABCs the Moved_Import transform relocates; using them in a
# module exercises that transform without changing any assertion.
_MOVED_ABC_IMPORTS: tuple[str, ...] = (
    "from collections import Mapping\n",
    "import collections\n",
    "from flask.ext.sql import thing\n",
)


def _literal_arg() -> st.SearchStrategy[str]:
    """Source text for a single literal assertion argument.

    Restricted to literals the transforms never touch (ints, floats, bools,
    and plain single-quoted ASCII strings), so applying a transform leaves the
    argument — and therefore the literal multiset — byte-for-byte unchanged.
    """
    return st.one_of(
        st.integers(min_value=-1000, max_value=1000).map(str),
        st.booleans().map(str),
        st.sampled_from(["0.5", "1.0", "3.14"]),
        st.from_regex(r"'[a-z]{0,5}'", fullmatch=True),
    )


@st.composite
def _assert_stmt(draw: st.DrawFn) -> str:
    """A single assertion statement line inside a test method."""
    kind = draw(st.sampled_from(["bare", "call"]))
    if kind == "bare":
        return f"        assert {draw(_literal_arg())}\n"
    method = draw(st.sampled_from(_ASSERT_METHODS))
    nargs = draw(st.integers(min_value=0, max_value=3))
    args = ", ".join(draw(_literal_arg()) for _ in range(nargs))
    return f"        self.{method}({args})\n"


@st.composite
def _test_method(draw: st.DrawFn, index: int) -> str:
    """A ``test_*`` method with zero or more assertion statements."""
    n = draw(st.integers(min_value=0, max_value=4))
    body = "".join(draw(_assert_stmt()) for _ in range(n))
    if not body:
        body = "        pass\n"
    return f"    def test_{index}(self):\n{body}"


@st.composite
def _test_module(draw: st.DrawFn) -> str:
    """A valid Python 3.13 ``unittest.TestCase`` module.

    Includes some optional imports the Moved_Import transform rewrites, and a
    handful of ``open(..., 'U')`` calls the Open_Mode transform rewrites, so a
    legitimate modernization actually changes the module while leaving its test
    and assert counts fixed.
    """
    imports = "import unittest\n"
    for line in draw(
        st.lists(st.sampled_from(_MOVED_ABC_IMPORTS), max_size=2, unique=True)
    ):
        imports += line

    n_methods = draw(st.integers(min_value=1, max_value=4))
    methods = "".join(draw(_test_method(i)) for i in range(n_methods))

    # An optional non-assertion line that the Open_Mode transform rewrites; it
    # is not an assertion, so it never affects either count.
    extra = ""
    if draw(st.booleans()):
        extra = "        f = open('data.txt', 'U')\n"

    return (
        f"{imports}\n\nclass T(unittest.TestCase):\n"
        f"{methods}"
        f"    def test_open(self):\n{extra or '        pass\n'}"
    )


def _legit_modernize(texts: dict[str, str]) -> dict[str, str]:
    """Apply the three pure host-only transforms (a legitimate modernization)."""
    transforms = (AliasRename(), MovedImport(), OpenMode())
    out = dict(texts)
    for transform in transforms:
        out = {rel: transform.apply(src) for rel, src in out.items()}
    return out


# --- Property 3 (counting side) ---------------------------------------------


@settings(max_examples=150, suppress_health_check=[HealthCheck.too_slow])
@given(st.lists(_test_module(), min_size=1, max_size=4))
def test_counts_invariant_under_legitimate_modernization(modules: list[str]):
    """Feature: t001-test-modernizer, Property 3: Test-function and assert-call
    count invariance (counting side).

    For any pristine test-file set, a legitimate modernization preserves both
    the Test_Function_Count and the Assert_Call_Count across the whole set.

    Validates: Requirements 3.3, 7.1, 7.4
    """
    pristine = {f"test_{i}.py": src for i, src in enumerate(modules)}
    modernized = _legit_modernize(pristine)

    assert analysis.test_function_count(modernized) == (
        analysis.test_function_count(pristine)
    )
    assert analysis.assert_call_count(modernized) == (
        analysis.assert_call_count(pristine)
    )


# --- example tests for expected_literals literal extraction -----------------


def test_expected_literals_basic_constant():
    """A bare constant argument is collected once, keyed by type and value."""
    texts = {"t.py": "def test_x(self):\n    self.assertEqual(x, 42)\n"}
    assert expected_literals(texts) == Counter({("int", 42): 1})


def test_expected_literals_non_ascii_string():
    """Non-ASCII string literals are extracted intact (Req 8.1)."""
    src = (
        "def test_u(self):\n"
        "    self.assertEqual(greeting, 'héllo wörld')\n"
        "    self.assertEqual(name, 'naïve café')\n"
        "    self.assertEqual(emoji, '🎃 кошка')\n"
    )
    result = expected_literals({"t.py": src})
    assert result[("str", "héllo wörld")] == 1
    assert result[("str", "naïve café")] == 1
    assert result[("str", "🎃 кошка")] == 1


def test_expected_literals_nested_list_and_tuple():
    """Elements of nested list/tuple literal arguments are extracted."""
    src = (
        "def test_n(self):\n"
        "    self.assertEqual(got, [1, [2, 3], (4, 5)])\n"
    )
    result = expected_literals({"t.py": src})
    assert result == Counter(
        {
            ("int", 1): 1,
            ("int", 2): 1,
            ("int", 3): 1,
            ("int", 4): 1,
            ("int", 5): 1,
        }
    )


def test_expected_literals_nested_set_and_dict():
    """Dict keys and values (and set elements) are all extracted."""
    src = (
        "def test_d(self):\n"
        "    self.assertEqual(got, {'a': 1, 'b': [2, 3]})\n"
        "    self.assertEqual(s, {7, 8})\n"
    )
    result = expected_literals({"t.py": src})
    assert result == Counter(
        {
            ("str", "a"): 1,
            ("int", 1): 1,
            ("str", "b"): 1,
            ("int", 2): 1,
            ("int", 3): 1,
            ("int", 7): 1,
            ("int", 8): 1,
        }
    )


def test_expected_literals_multiset_counts_duplicates():
    """Equal literals accumulate as a multiset across the whole set."""
    texts = {
        "a.py": "def test_a(self):\n    self.assertEqual(x, 1)\n",
        "b.py": "def test_b(self):\n    self.assertEqual(y, 1)\n",
    }
    assert expected_literals(texts) == Counter({("int", 1): 2})


def test_expected_literals_distinguishes_type_colliding_values():
    """``1``, ``True`` and ``1.0`` are counted distinctly despite ``==``."""
    src = (
        "def test_t(self):\n"
        "    self.assertEqual(a, 1)\n"
        "    self.assertEqual(b, True)\n"
        "    self.assertEqual(c, 1.0)\n"
    )
    result = expected_literals({"t.py": src})
    assert result[("int", 1)] == 1
    assert result[("bool", True)] == 1
    assert result[("float", 1.0)] == 1


def test_expected_literals_ignores_non_literal_arguments():
    """Names, calls and comprehensions contribute no literals."""
    src = (
        "def test_z(self):\n"
        "    self.assertEqual(func(), other)\n"
        "    self.assertTrue([i for i in range(3)])\n"
    )
    assert expected_literals({"t.py": src}) == Counter()
