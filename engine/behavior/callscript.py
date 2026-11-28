"""Call_Script generation over a package's public API (Req 1).

Discovers the callable public names of the target module (inside the
Record_Sandbox, never on the host, so import side effects stay contained) and
renders a script of bare call statements using only literal arguments. The
script carries no expected values, assertions, or comparisons; each line has a
stable 1-based index used as the call's identity across Record and Replay.
Generation never executes the rendered script. This module is not a migration
rule and defines no RULE_ID.
"""
from __future__ import annotations

import json
import keyword
from dataclasses import dataclass

import engine.sandbox as sandbox
from engine.sandbox import SandboxError, _container_cmd, _run

from .model import Call, CallScript
from .sandbox38 import RECORD_IMAGE, ensure_record_image

TEST_TIMEOUT_S = sandbox.TEST_TIMEOUT_S

# A fixed canonical pool of Literal_Argument values the generator draws from.
# These are Python literal displays only -- never names, attributes, operators,
# or nested calls (Req 1.2).
LITERAL_POOL = [
    "0", "1", "-1", '""', '"necro"', "True", "False", "None",
    "[]", "{}", "[1, 2, 3]", '{"k": "v"}',
]


@dataclass(frozen=True)
class ApiTarget:
    """One callable public target discovered in the module.

    ``qualname`` is dotted relative to the top-level module (e.g. ``slugify`` or
    ``Parser.parse``); ``arity`` is the number of positional parameters the
    generator may fill; ``param_kinds`` records the parameter kinds for possible
    future shaping.
    """

    qualname: str
    arity: int
    param_kinds: tuple[str, ...]


# In-container probe: imports the module, honors ``__all__`` when present, else
# applies the underscore rule, and emits one JSON list of (qualname, arity,
# param_kinds) to stdout. It calls nothing (Req 1.4).
PROBE_SOURCE = r'''
import importlib, inspect, json, sys

MOD = __MODULE_NAME__


def param_kinds(fn):
    try:
        sig = inspect.signature(fn)
    except (ValueError, TypeError):
        return []
    kinds = []
    for p in sig.parameters.values():
        if p.name in ("self", "cls"):
            continue
        kinds.append(p.kind.name)
    return kinds


def positional_arity(kinds):
    return sum(1 for k in kinds
               if k in ("POSITIONAL_ONLY", "POSITIONAL_OR_KEYWORD"))


def public_members(obj):
    all_ = getattr(obj, "__all__", None)
    if all_ is not None:
        names = [n for n in all_ if isinstance(n, str)]
    else:
        names = [n for n in dir(obj) if not n.startswith("_")]
    return names


def main():
    try:
        mod = importlib.import_module(MOD)
    except Exception as exc:
        sys.stdout.write("===PROBEFAIL===" + type(exc).__name__ + ": " + str(exc) + "\n")
        sys.exit(60)
    targets = []
    for name in public_members(mod):
        try:
            obj = getattr(mod, name)
        except Exception:
            continue
        if inspect.isfunction(obj) or inspect.isbuiltin(obj):
            kinds = param_kinds(obj)
            targets.append((name, positional_arity(kinds), kinds))
        elif inspect.isclass(obj):
            kinds = param_kinds(obj)
            targets.append((name, positional_arity(kinds), kinds))
            for mname in dir(obj):
                if mname.startswith("_"):
                    continue
                try:
                    member = getattr(obj, mname)
                except Exception:
                    continue
                if inspect.isfunction(member):
                    mk = param_kinds(member)
                    targets.append((name + "." + mname, positional_arity(mk), mk))
    sys.stdout.write("===TARGETS===" + json.dumps(targets) + "\n")
    sys.stdout.write("===PROBE_DONE===\n")


main()
'''


def _probe_script(module_name: str, release_date: str) -> str:
    probe = PROBE_SOURCE.replace("__MODULE_NAME__", json.dumps(module_name))
    exclude = f'--exclude-newer "{release_date}" ' if release_date else ""
    return (
        "set -u\n"
        'sd=$(find /work/src -mindepth 1 -maxdepth 1 -type d | head -n1)\n'
        '[ -n "$sd" ] || { echo "===NO_SDIST==="; exit 33; }\n'
        f'uv pip install --system {exclude}"$sd" '
        "> /tmp/probe-install.log 2>&1 || { echo '===INSTALLFAIL==='; "
        "tail -n 40 /tmp/probe-install.log; exit 32; }\n"
        "cat > /tmp/probe.py <<'PROBEEOF'\n"
        + probe +
        "\nPROBEEOF\n"
        "python /tmp/probe.py\n")


def public_api(module_name: str, ctx: dict | None = None,
               release_date: str = "", name: str = "necro-behavior-probe"
               ) -> list[ApiTarget]:
    """Return the callable public targets of ``module_name`` (Req 1.4).

    Discovery runs INSIDE the Record_Sandbox: the probe imports the module (so
    any import side effects stay contained), honors ``__all__`` when present and
    otherwise applies the underscore rule, and emits ``(qualname, arity,
    param_kinds)`` for each function, class, or public-class method. The host
    never imports the package.
    """
    if ctx is None:
        raise SandboxError("public_api discovery requires the runner ctx (work dir)")
    ensure_record_image()
    work = ctx["work"]
    script = _probe_script(module_name, release_date)
    code, out = _run(_container_cmd(RECORD_IMAGE, work, name, script),
                     TEST_TIMEOUT_S, name)
    if "===PROBE_DONE===" not in out or "===TARGETS===" not in out:
        raise SandboxError(
            f"public-API discovery failed (exit {code}):\n{out[-1200:]}")
    payload = out.split("===TARGETS===", 1)[1].splitlines()[0]
    rows = json.loads(payload)
    return [ApiTarget(qualname=q, arity=int(a), param_kinds=tuple(k))
            for q, a, k in rows]


def render_call(target: ApiTarget, index: int) -> str:
    """Render one bare call line for a target using literal arguments only.

    Favors zero- and one-argument calls so a meaningful number of calls execute
    without raising (the ten-kept-call floor). A ``Class.method`` target is
    rendered as ``pkg.Class().method(...)``; a plain function as ``pkg.func(...)``.
    """
    # Choose up to `arity` literal arguments from the pool, cycling through it so
    # successive calls to the same target vary their arguments.
    n = min(target.arity, 2)
    args = [LITERAL_POOL[(index + i) % len(LITERAL_POOL)] for i in range(n)]
    arglist = ", ".join(args)
    return arglist


def generate(tree, pkg_info: dict, targets: list[ApiTarget] | None = None,
             module_name: str | None = None) -> CallScript:
    """Produce a `CallScript` of bare literal-argument public calls (Req 1).

    The top-level importable module name is derived from the distribution (or
    supplied directly for testing). For each discovered target one bare call line
    is emitted using ONLY literal arguments from the canonical pool -- never
    names, attributes, operators, or nested calls. The script contains no
    expected values, assertions, or comparisons; each line carries a stable
    1-based index. The rendered script is never executed here.
    """
    if module_name is None:
        module_name = _module_name_from_pkg_info(pkg_info)
    if targets is None:
        raise SandboxError(
            "generate requires discovered targets (call public_api first)")
    lines: list[str] = []
    calls: list[Call] = []
    index = 1
    for target in targets:
        parts = target.qualname.split(".")
        # Defensive: never render a segment that is not a valid identifier or is
        # a Python keyword (``dir()`` cannot surface such attribute names, but an
        # invalid line would be a syntax error the validator could not parse).
        if any(not p.isidentifier() or keyword.iskeyword(p) for p in parts):
            continue
        if len(parts) == 1:
            prefix = f"{module_name}.{parts[0]}"
            arglist = render_call(target, index)
            text = f"{prefix}({arglist})"
        else:
            cls, method = parts[0], parts[1]
            arglist = render_call(target, index)
            text = f"{module_name}.{cls}().{method}({arglist})"
        calls.append(Call(index=index, text=text))
        lines.append(text)
        index += 1
    return CallScript(module_name=module_name, calls=tuple(calls),
                      text="\n".join(lines) + ("\n" if lines else ""))


def _module_name_from_pkg_info(pkg_info: dict) -> str:
    """Derive the top-level importable module name from PyPI metadata.

    Uses the distribution name, normalized to an importable identifier
    (``Flask-Cache`` -> ``flask_cache``). This is a best-effort default; the
    orchestrator may pass ``module_name`` explicitly when it knows better.
    """
    name = (pkg_info or {}).get("info", {}).get("name", "")
    return name.replace("-", "_").replace(".", "_").lower()
