"""AST-based counting and literal extraction for the Verifier invariants.

Scope and intent (see .kiro/specs/t001-test-modernizer/design.md):

This module will hold the structural facts the Verifier compares across the
pristine and modernized test sets, computed with the standard-library ``ast``
module (pure parsing on the host — ``ast.parse`` executes nothing):

- ``test_function_count`` — ``FunctionDef``/``AsyncFunctionDef`` named ``test*``;
- ``assert_call_count`` — bare ``assert`` statements plus ``assert*``/``fail*``
  attribute-call assertions;
- ``expected_literals`` — the multiset of literal-valued assertion arguments.

Because counts are derived from the parse tree rather than from regexes, they
are robust to formatting and whitespace, and invariant under the pure renames
the transforms perform.

Unparseable input fails loudly: ``ast.parse`` raises ``SyntaxError`` and these
helpers surface it as ``ModernizeError`` rather than guessing a count. Callers
pass post-transform text (parseable on Python 3.13) so both the modernized set
and the Verifier's independent re-application are compared on the same basis.
"""
from __future__ import annotations

import ast
from collections import Counter


def _parse(rel: str, text: str) -> ast.Module:
    """Parse one module's source, failing loudly on a syntax error.

    ``ast.parse`` only builds the parse tree; it never executes the source.
    """
    # Imported lazily to avoid a circular import: engine.modernize.__init__
    # imports from sibling modules at package load time.
    from engine.modernize import ModernizeError

    try:
        return ast.parse(text)
    except SyntaxError as exc:
        raise ModernizeError(
            f"could not parse test module {rel!r}: {exc}"
        ) from exc


def _is_test_function(node: ast.AST) -> bool:
    """True for a function/method whose name identifies it as a test."""
    return isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and (
        node.name.startswith("test")
    )


def _is_assert_call(node: ast.AST) -> bool:
    """True for an ``assert*``/``fail*`` attribute-call assertion.

    Matches calls of the form ``<receiver>.<name>(...)`` where ``<name>`` starts
    with ``assert`` or ``fail`` (the unittest ``assert*``/``fail*`` methods). The
    receiver is not constrained, so ``self.assertEqual(...)`` and any aliased
    receiver count alike. Alias renames change the ``<name>`` token but not
    whether the node is an assertion call, so the count is invariant under
    Alias_Rename.
    """
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    if not isinstance(func, ast.Attribute):
        return False
    return func.attr.startswith("assert") or func.attr.startswith("fail")


def test_function_count(texts: dict[str, str]) -> int:
    """Count test functions across the test-file set.

    Counts every ``FunctionDef``/``AsyncFunctionDef`` whose name starts with
    ``test``, anywhere in each module (including methods inside ``TestCase``
    subclasses). This is the ``Test_Function_Count`` (Req 7.1).
    """
    total = 0
    for rel, text in texts.items():
        tree = _parse(rel, text)
        for node in ast.walk(tree):
            if _is_test_function(node):
                total += 1
    return total


def assert_call_count(texts: dict[str, str]) -> int:
    """Count assertions across the test-file set.

    Counts both bare ``assert`` statements (``ast.Assert`` nodes) and unittest
    assertion calls (``assert*``/``fail*`` attribute calls). This is the
    ``Assert_Call_Count`` (Req 7.1).
    """
    total = 0
    for rel, text in texts.items():
        tree = _parse(rel, text)
        for node in ast.walk(tree):
            if isinstance(node, ast.Assert):
                total += 1
            elif _is_assert_call(node):
                total += 1
    return total


def _literal_values(arg: ast.AST) -> list[object]:
    """Extract literal values from one assertion argument.

    A bare ``ast.Constant`` yields its value; a literal ``list``/``tuple``/
    ``set``/``dict`` yields the values of its literal elements (and dict keys).
    Non-literal arguments (names, calls, comprehensions) yield nothing.
    """
    if isinstance(arg, ast.Constant):
        return [arg.value]
    values: list[object] = []
    if isinstance(arg, (ast.List, ast.Tuple, ast.Set)):
        for elt in arg.elts:
            values.extend(_literal_values(elt))
    elif isinstance(arg, ast.Dict):
        for key in arg.keys:
            if key is not None:  # None marks a ``**mapping`` unpack
                values.extend(_literal_values(key))
        for value in arg.values:
            values.extend(_literal_values(value))
    return values


def expected_literals(texts: dict[str, str]) -> Counter:
    """Collect the multiset of literal expected values in assertions.

    For every assertion call, gathers the literal-valued arguments: bare
    ``ast.Constant`` values and the elements of literal ``list``/``tuple``/
    ``set``/``dict`` arguments. These are the ``Expected_Literal`` values a test
    checks against (Req 8.1). None of the four transforms touch assertion
    arguments, so this multiset is invariant under a legitimate modernization.

    Values are keyed by ``(type name, value)`` so literals that compare equal
    but differ in type (for example ``1`` and ``True``, or ``1`` and ``1.0``)
    are counted distinctly.
    """
    counter: Counter = Counter()
    for rel, text in texts.items():
        tree = _parse(rel, text)
        for node in ast.walk(tree):
            if not _is_assert_call(node):
                continue
            for arg in node.args:
                for value in _literal_values(arg):
                    counter[(type(value).__name__, value)] += 1
    return counter
