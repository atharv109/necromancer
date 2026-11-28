"""c001 behavior-match capability: the orchestrator and public surface.

This package proves revival of a package that has NO runnable test suite by
showing its public API behaves on Python 3.13 exactly as it did in its release
era. It is a verification CAPABILITY, not a migration rule: it defines no
RULE_ID, is never registered in ``engine.rules.RULE_FILES``, and makes no source
or test edits of its own (all source modernization stays the work of the
existing ``r0NN`` rules, invoked between Record and Replay via ``apply_rules``).

``run_behavior_match`` drives the four stages (generate+validate, record, replay,
verdict) plus the oracle-integrity guard, and owns every ``EventWriter`` call so
the runner stays the single caller that decides whether to engage c001.
"""
from __future__ import annotations

import engine.source as source
from engine.sandbox import SandboxError

from . import callscript, record, replay, store, verdict
from .validator import CallScriptRejected, FORBIDDEN_NAMES


def _public_names(module_name: str, targets) -> set[str]:
    """The set of leading callee names the validator should accept.

    Every rendered line starts with ``<module_name>.`` so the module name is the
    callee root the validator checks against.
    """
    return {module_name}


def _tree_modules(tree) -> set[str]:
    """Top-level importable modules the package's own source provides
    (``x.py`` or ``x/__init__.py`` at the source root or under ``src/``).
    A supplied script may only call into these, never the stdlib."""
    mods = set()
    for rel in tree.relpaths(".py"):
        parts = rel.split("/")
        if parts[0] == "src" and len(parts) > 1:
            parts = parts[1:]
        if len(parts) == 1 and parts[0] != "setup.py":
            mods.add(parts[0][:-3])
        elif len(parts) == 2 and parts[1] == "__init__.py":
            mods.add(parts[0])
    return {m for m in mods if m.isidentifier()}


def _defined_names(tree) -> set[str]:
    """Names the package's own source DEFINES: functions, classes, assignment
    targets at any depth, and its module/package names. Names it only imports
    (``import shutil``) are not included."""
    import ast as _ast
    names = set()
    for rel in tree.relpaths(".py"):
        parts = rel[:-3].split("/")
        names.update(p for p in parts if p.isidentifier() and p != "__init__")
        try:
            mod = _ast.parse(tree.read(rel))
        except (SyntaxError, ValueError):
            continue
        for node in _ast.walk(mod):
            if isinstance(node, (_ast.FunctionDef, _ast.AsyncFunctionDef, _ast.ClassDef)):
                names.add(node.name)
            elif isinstance(node, (_ast.Assign, _ast.AnnAssign, _ast.AugAssign)):
                for t in (node.targets if isinstance(node, _ast.Assign) else [node.target]):
                    for n in _ast.walk(t):
                        if isinstance(n, _ast.Name):
                            names.add(n.id)
                        elif isinstance(n, _ast.Attribute) and isinstance(n.value, _ast.Name)                                 and n.value.id == "self":
                            names.add(n.attr)
    return names


def _module_file(tree, dotted: str):
    """The source file of module ``dotted`` (``pkg.sub``) in the tree, or None."""
    rels = set(tree.relpaths(".py"))
    for prefix in ("", "src/"):
        base = prefix + dotted.replace(".", "/")
        for rel in (base + "/__init__.py", base + ".py"):
            if rel in rels:
                return rel
    return None


def _bound_names(text: str):
    """Names bound at a module's top level (defs, classes, assignments,
    imports, also under if/try); None when it star-imports (unknowable)."""
    import ast as _ast
    try:
        mod = _ast.parse(text)
    except (SyntaxError, ValueError):
        return None
    names = set()
    stack = list(mod.body)
    while stack:
        node = stack.pop()
        if isinstance(node, (_ast.FunctionDef, _ast.AsyncFunctionDef, _ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, (_ast.Assign, _ast.AnnAssign)):
            for t in (node.targets if isinstance(node, _ast.Assign) else [node.target]):
                names.update(n.id for n in _ast.walk(t) if isinstance(n, _ast.Name))
        elif isinstance(node, (_ast.Import, _ast.ImportFrom)):
            for a in node.names:
                if a.name == "*":
                    return None
                names.add(a.asname or a.name.split(".")[0])
        elif isinstance(node, (_ast.If, _ast.Try)):  # guarded defs / imports
            stack.extend(node.body + node.orelse)
            stack.extend(getattr(node, "finalbody", []))
            for h in getattr(node, "handlers", []):
                stack.extend(h.body)
    return names


def _head(call) -> list:
    """``pkg.a.b(...).m()`` -> ['a', 'b']: the attributes before the first call."""
    import ast as _ast
    node, attrs = call.func, []
    while True:
        if isinstance(node, _ast.Attribute):
            attrs.append(node.attr)
            node = node.value
        elif isinstance(node, _ast.Call):  # keep only what precedes the innermost call
            attrs = []
            node = node.func
        else:
            return attrs[::-1]


def check_supplied_against_tree(script, tree):
    """A supplied script may only reach the package's own API, and every call
    must be reachable. Its root must be a top-level module of the package;
    every attribute in it a name the package's source defines (an allowlist,
    not a denylist); and each call's dotted path resolves through the source
    tree (submodule files become driver imports) to a name bound at that
    module's top level. Returns the script with its imports."""
    import ast as _ast
    import dataclasses
    own = _tree_modules(tree)
    if script.module_name not in own:
        raise CallScriptRejected(
            f"Call_Script rejected: {script.module_name!r} is not a top-level module "
            f"of this package (has {sorted(own)})")
    parsed = _ast.parse(script.text)
    defined = _defined_names(tree)
    for node in _ast.walk(parsed):
        if isinstance(node, _ast.Attribute) and node.attr not in defined:
            raise CallScriptRejected(
                f"Call_Script rejected: {node.attr!r} at line {node.lineno} is not defined "
                f"by the package's own source")
    imports = set()
    for stmt in parsed.body:
        head, mod, i = _head(stmt.value), script.module_name, 0
        while i < len(head) and _module_file(tree, mod + "." + head[i]):
            mod = mod + "." + head[i]
            imports.add(mod)
            i += 1
        if i == len(head):
            raise CallScriptRejected(
                f"Call_Script rejected: line {stmt.lineno} calls module {mod!r} itself")
        bound = _bound_names(tree.read(_module_file(tree, mod)))
        if bound is not None and head[i] not in bound:
            raise CallScriptRejected(
                f"Call_Script rejected: {head[i]!r} at line {stmt.lineno} is not bound in "
                f"module {mod!r} (if a submodule defines it, call {mod}.<submodule>.{head[i]})")
    return dataclasses.replace(script, imports=tuple(sorted(imports)))


def run_behavior_match(package, tree, ctx, w, run_id, pkg_info, apply_rules) -> dict:
    """Drive the behavior-match pipeline and return the verdict dict (Req 5-11).

    Generates and validates the Call_Script (a rejection becomes a ``failed``
    verdict and Record is never reached -- Req 2.7); records the oracle twice and
    filters nondeterminism; stores the Recording with its checksum; invokes
    ``apply_rules`` so the existing migration rules modernize the source (c001
    never reimplements the rule loop and edits nothing itself -- Req 9);
    re-verifies the checksum, replays on 3.13, and decides. Every behavior event
    is written through ``w`` (the runner's EventWriter): one ``behavior_call`` per
    Kept_Call and the final ``verdict`` carrying ``behavior_matched``,
    ``behavior_calls_kept/matched/dropped``, and (on a mismatch) ``behavior_first_mismatch``. Fails
    loudly on any SandboxError or RecordingTampered -- no behavior-matched verdict
    rests on an error (Req 10.4).
    """
    release_date = source.sdist_before_date(pkg_info or {}) or ""
    cname = ctx.get("cname") or ("necro-behavior-" + run_id[:30])

    # Stage 1: generate + validate the Call_Script. A rejection never proceeds
    # to Record. A script written outside the engine (ctx["call_script"], e.g.
    # by an LLM worker) replaces generation and passes the stricter
    # supplied-script check: no comments, one module, 20-50 calls.
    from .validator import validate_or_raise, validate_supplied
    supplied = ctx.get("call_script")
    try:
        if supplied is not None:
            script = validate_supplied(supplied)
            module_name = script.module_name
            script = check_supplied_against_tree(script, tree)
        else:
            module_name = callscript._module_name_from_pkg_info(pkg_info or {})
            targets = callscript.public_api(module_name, ctx=ctx,
                                            release_date=release_date,
                                            name=cname + "-probe")
            script = callscript.generate(tree, pkg_info or {}, targets=targets,
                                         module_name=module_name)
            validate_or_raise(script.text, _public_names(module_name, targets))
    except CallScriptRejected as exc:
        return _write_failed(w, str(exc)[:290],
                             kept=0, matched=0, dropped=0, first_mismatch=None)
    ctx["behavior_module"] = module_name  # apply_rules probes this import

    # Stage 2: record the oracle twice and filter nondeterminism.
    recording = record.record_oracle(script, tree, ctx, release_date,
                                      cname + "-record")

    # Stage 3: store the Recording with its checksum (write-once).
    store.write_recording(run_id, recording)

    # Stage 4: let the existing migration rules modernize the source, THEN
    # re-verify the checksum and replay on 3.13 (Req 5.1, 11.3). c001 makes no
    # edits itself.
    apply_rules()
    verified = store.load_verified_recording(run_id)

    replayed = replay.replay(script, verified, tree, ctx, cname + "-replay")

    # Stage 5: decide and write the behavior events + the final verdict.
    bv = verdict.decide(verified, replayed)

    recorded_by_index = {idx: res for idx, _c, res in verified.kept_calls}
    call_text_by_index = {idx: c for idx, c, _r in verified.kept_calls}
    for rc in sorted(replayed, key=lambda r: r.index):
        w.write("behavior_call", index=rc.index,
                call=call_text_by_index.get(rc.index, ""),
                recorded=rc.recorded.repr, replayed=rc.replayed.repr,
                matched=rc.matched)

    return _write_verdict(w, bv)


def _write_verdict(w, bv) -> dict:
    """Write the final verdict event and return the runner-shaped verdict dict."""
    extra: dict = {
        "behavior_matched": bv.report_status == "revived (behavior-matched)",
        "behavior_calls_kept": int(bv.kept),
        "behavior_calls_matched": int(bv.matched),
        "behavior_calls_dropped": int(bv.dropped),
    }
    if bv.first_mismatch is not None:
        fm = bv.first_mismatch
        extra["behavior_first_mismatch"] = {
            "index": int(fm["index"]),
            "call": str(fm.get("call", "")),
            "recorded": str(fm["recorded"]),
            "replayed": str(fm["replayed"]),
        }
    event = w.write("verdict", status=bv.status, reason=bv.reason,
                    before={"passed": 0, "failed": 0, "errors": 0},
                    after={"passed": bv.matched, "failed": bv.kept - bv.matched,
                           "errors": 0},
                    **extra)
    result = dict(event)
    result["report_status"] = bv.report_status
    result["run_id"] = w.run_id
    result["rules_used"] = 0
    result["before"] = event["before"]
    result["after"] = event["after"]
    return result


def _write_failed(w, reason, kept, matched, dropped, first_mismatch) -> dict:
    from .model import BehaviorVerdict
    bv = BehaviorVerdict(
        status="failed", report_status="failed",
        kept=kept, matched=matched, dropped=dropped,
        first_mismatch=first_mismatch, reason=reason)
    return _write_verdict(w, bv)
