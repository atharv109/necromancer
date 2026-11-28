"""AST-based static validator for the Call_Script (Req 2).

Parses the script with ``ast.parse`` (executing nothing) and accepts it only
when every top-level statement is a bare ``Expr(Call(...))`` on a public-API
name whose arguments are all literal, and the module contains no forbidden
construct (assert, result comparison, error-hiding try/except, or any reference
to file I/O, network, subprocess, ``time``, or ``random``). Acceptance is
all-or-nothing; any violation raises ``CallScriptRejected`` loudly. This module
is not a migration rule and defines no RULE_ID.
"""
from __future__ import annotations

import ast

# Module-level names whose import or reference is forbidden anywhere in the
# script (file I/O / network / subprocess / time / random), per Req 2.6. ``open``
# is a builtin name, the rest are importable modules.
FORBIDDEN_NAMES = {
    "open", "io", "pathlib", "os", "socket", "http", "urllib",
    "requests", "subprocess", "time", "random",
}

# The ten comparison operators a result comparison may use (Req 2.4).
_COMPARE_OPS = (
    ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE,
    ast.Is, ast.IsNot, ast.In, ast.NotIn,
)


class CallScriptRejected(RuntimeError):
    """Raised when a Call_Script contains a forbidden or non-literal construct."""


def _is_literal_argument(node: ast.AST) -> bool:
    """The Literal_Argument predicate over an AST node (design Data Models).

    Admits ``Constant`` holding ``str``/``int``/``float``/``bool``/``None``/
    ``complex``, ``UnaryOp(USub|UAdd, numeric Constant)`` (so ``-1`` is a
    literal), and ``List``/``Tuple``/``Set``/``Dict`` displays whose every
    element (and dict key and value) is itself a Literal_Argument. Nothing else
    -- names, attributes, binops, calls, comprehensions, starred, non-literal
    keywords -- qualifies.
    """
    if isinstance(node, ast.Constant):
        return isinstance(node.value, (str, int, float, bool, complex)) or node.value is None
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        operand = node.operand
        return (isinstance(operand, ast.Constant)
                and isinstance(operand.value, (int, float, complex))
                and not isinstance(operand.value, bool))
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return all(_is_literal_argument(el) for el in node.elts)
    if isinstance(node, ast.Dict):
        if any(k is None for k in node.keys):  # dict unpacking {**d}
            return False
        return all(_is_literal_argument(k) for k in node.keys) and \
            all(_is_literal_argument(v) for v in node.values)
    return False


def _callee_name(func: ast.AST) -> str | None:
    """Resolve a call's callee to the leading public name, or None.

    ``pkg.func`` -> ``pkg``; ``pkg.Class(...).method`` -> ``pkg``; a bare
    ``func`` -> ``func``. Returns the root ``Name`` id so the caller can check
    it against the public-API surface.
    """
    while isinstance(func, ast.Attribute):
        func = func.value
    if isinstance(func, ast.Call):
        return _callee_name(func.func)
    if isinstance(func, ast.Name):
        return func.id
    return None


def _reject(construct: str, lineno: int) -> None:
    raise CallScriptRejected(
        f"Call_Script rejected: {construct} at line {lineno}")


def _check_no_forbidden(tree: ast.Module) -> None:
    """Reject assert, result comparison, error-hiding try/except, and any
    reference to a forbidden module or builtin (Req 2.3-2.6)."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Assert):
            _reject("assert statement", node.lineno)
        if isinstance(node, ast.Compare):
            for op in node.ops:
                if isinstance(op, _COMPARE_OPS):
                    _reject(f"result comparison ({type(op).__name__})", node.lineno)
        if isinstance(node, ast.Try):
            for handler in node.handlers:
                if not _handler_reraises(handler):
                    _reject("error-hiding try/except", node.lineno)
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".", 1)[0]
                if root in FORBIDDEN_NAMES:
                    _reject(f"import of forbidden module {root!r}", node.lineno)
        if isinstance(node, ast.ImportFrom):
            root = (node.module or "").split(".", 1)[0]
            if root in FORBIDDEN_NAMES:
                _reject(f"import from forbidden module {root!r}", node.lineno)
        if isinstance(node, ast.Name) and node.id in FORBIDDEN_NAMES:
            _reject(f"reference to forbidden name {node.id!r}", node.lineno)
        # Supplied scripts are further allowlisted to names the package defines
        # (engine.behavior.check_supplied_against_tree); generated ones use the
        # discovered public API, which may legitimately name e.g. ``pkg.io``.
        if isinstance(node, ast.Attribute) and node.attr.startswith("_"):
            _reject(f"non-public attribute {node.attr!r}", node.lineno)
        if isinstance(node, ast.Attribute):
            root = node
            while isinstance(root, ast.Attribute):
                root = root.value
            if isinstance(root, ast.Name) and root.id in FORBIDDEN_NAMES:
                _reject(f"reference to forbidden name {root.id!r}", node.lineno)


def _handler_reraises(handler: ast.ExceptHandler) -> bool:
    """True iff the except handler re-raises (so it does not hide the error)."""
    for node in ast.walk(handler):
        if isinstance(node, ast.Raise):
            return True
    return False


def validate_or_raise(script_text: str, public_names: set[str]) -> None:
    """Accept a pure-call literal-argument script, else raise loudly (Req 2).

    Parses with ``ast.parse`` (never executes -- Req 2.1) and accepts only when
    every top-level statement is a bare ``Expr(Call(...))`` whose callee resolves
    to a Public_API name and all arguments are Literal_Arguments, and the module
    contains no Forbidden_Construct (Req 2.2). Any violation raises
    ``CallScriptRejected`` naming the construct and the 1-based line (Req 2.7).
    Acceptance is all-or-nothing.
    """
    try:
        tree = ast.parse(script_text)
    except SyntaxError as exc:
        raise CallScriptRejected(
            f"Call_Script rejected: syntax error at line {exc.lineno}: {exc.msg}")

    # Forbidden constructs first, so their specific message wins over the
    # generic "not a bare public call" message.
    _check_no_forbidden(tree)

    for stmt in tree.body:
        if not isinstance(stmt, ast.Expr) or not isinstance(stmt.value, ast.Call):
            _reject("statement that is not a bare public call", stmt.lineno)
        call = stmt.value
        name = _callee_name(call.func)
        if name is None or name not in public_names:
            _reject(f"call on a non-public name ({name!r})", stmt.lineno)
        for c in _chain_calls(call):  # pkg.C(<args>).m(<args>): both arg lists
            for arg in c.args:
                if isinstance(arg, ast.Starred) or not _is_literal_argument(arg):
                    _reject("non-literal argument", stmt.lineno)
            for kw in c.keywords:
                if kw.arg is None or not _is_literal_argument(kw.value):
                    _reject("non-literal keyword argument", stmt.lineno)


def _chain_calls(call: ast.Call) -> list:
    """The call and every call in its callee chain (``pkg.C(1).m(2)``)."""
    calls, node = [], call
    while True:
        if isinstance(node, ast.Call):
            calls.append(node)
            node = node.func
        elif isinstance(node, ast.Attribute):
            node = node.value
        else:
            return calls


MIN_SUPPLIED_CALLS, MAX_SUPPLIED_CALLS = 20, 50


def validate_supplied(script_text: str):
    """Validate a Call_Script written outside the engine; return its CallScript.

    On top of ``validate_or_raise``: the script may carry no comments (a
    ``# -> 'x'`` note is an expected value the AST never sees), every call
    must root at one module, and it must hold 20-50 calls. Each top-level
    statement becomes one Call, indexed 1..n in source order.
    """
    import io
    import tokenize

    from .model import Call, CallScript

    try:
        for tok in tokenize.generate_tokens(io.StringIO(script_text).readline):
            if tok.type == tokenize.COMMENT:
                _reject("comment (no expected values or notes allowed)", tok.start[0])
        tree = ast.parse(script_text)
    except (SyntaxError, tokenize.TokenError) as exc:
        raise CallScriptRejected(f"Call_Script rejected: syntax error: {exc}")
    roots = {_callee_name(s.value.func) for s in tree.body
             if isinstance(s, ast.Expr) and isinstance(s.value, ast.Call)}
    roots.discard(None)
    if len(roots) != 1:
        raise CallScriptRejected(
            f"Call_Script rejected: calls must root at exactly one module, got {sorted(roots)}")
    module_name = roots.pop()
    validate_or_raise(script_text, {module_name})
    n = len(tree.body)
    if not MIN_SUPPLIED_CALLS <= n <= MAX_SUPPLIED_CALLS:
        raise CallScriptRejected(
            f"Call_Script rejected: {n} calls (need {MIN_SUPPLIED_CALLS}-{MAX_SUPPLIED_CALLS})")
    calls = tuple(Call(index=i, text=ast.get_source_segment(script_text, s))
                  for i, s in enumerate(tree.body, 1))
    return CallScript(module_name=module_name, calls=calls,
                      text="\n".join(c.text for c in calls) + "\n")
