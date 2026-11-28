"""Record stage and shared result shaping (Req 3, 4).

Runs the validated Call_Script twice inside the Record_Sandbox
(``python:3.8-slim`` under the standard hardening), with dependencies resolved
as of the package's release date (``uv pip install --exclude-newer``), recording
each call's stable result. A nondeterminism filter drops any call whose two runs
disagree; the surviving set is the Recording -- the release-era oracle. The host
never runs package code. ``stable_repr`` and the recorded-result shaping defined
here are the single basis both Record and Replay compare on. This module is not a
migration rule and defines no RULE_ID.
"""
from __future__ import annotations

import json
import re

import engine.sandbox as sandbox
from engine.sandbox import SandboxError, _container_cmd, _run

from .model import Call, CallScript, RecordedResult, Recording
from .sandbox38 import RECORD_IMAGE, ensure_record_image

# Object-identity hex address in a default repr, e.g. ``<x object at 0x7f...>``.
# Masked so two runs that place the same object at different addresses compare
# equal.
_ADDR_RE = re.compile(r"(?<= at 0x)[0-9A-Fa-f]+")

TEST_TIMEOUT_S = sandbox.TEST_TIMEOUT_S


def stable_repr(value) -> str:
    """Return a determinism-masked ``repr`` of a value (Req 3.4, 5.3).

    ``repr(value)`` is computed, then two spurious sources of run-to-run
    variation are removed: object-identity hex addresses (``<... at 0x7f...>``
    becomes ``<... at 0xADDR>``) and the iteration order of ``set``/``dict``
    (their elements are re-rendered sorted by element ``repr``). If ``repr``
    itself raises, the exception from ``repr`` is recorded deterministically as
    its type name plus message, so even that case is stable. This one function
    is the single basis both the Record and Replay drivers compare on.
    """
    if isinstance(value, (set, frozenset)):
        try:
            inner = sorted(stable_repr(v) for v in value)
        except Exception as exc:  # unorderable or failing element repr
            return _shape_exc(exc)
        prefix = "frozenset(" if isinstance(value, frozenset) else ""
        if isinstance(value, frozenset):
            body = "{" + ", ".join(inner) + "}" if inner else "set()"
            return "frozenset(" + body + ")"
        return "{" + ", ".join(inner) + "}" if inner else "set()"
    if isinstance(value, dict):
        try:
            items = sorted(
                (stable_repr(k), stable_repr(v)) for k, v in value.items())
        except Exception as exc:
            return _shape_exc(exc)
        return "{" + ", ".join(f"{k}: {v}" for k, v in items) + "}"
    try:
        raw = repr(value)
    except Exception as exc:
        return _shape_exc(exc)
    return _ADDR_RE.sub("ADDR", raw)


def _shape_exc(exc: BaseException) -> str:
    """Shape an exception exactly as ``f"{type.__name__}: {message}"`` (Req 3.5)."""
    return f"{type(exc).__name__}: {exc}"


def recorded_value(value) -> RecordedResult:
    """Build the value-case RecordedResult carrying ``stable_repr(value)``."""
    return RecordedResult(kind="value", repr=stable_repr(value))


def recorded_raised(exc: BaseException) -> RecordedResult:
    """Build the raised-case RecordedResult: type name plus message (Req 3.5)."""
    return RecordedResult(kind="raised", repr=_shape_exc(exc))


def nondeterminism_filter(module_name: str,
                          run_a: dict[int, RecordedResult],
                          run_b: dict[int, RecordedResult],
                          calls: dict[int, str]) -> Recording:
    """Keep exactly the calls reproducible across both Record runs (Req 4).

    For each call index present in both runs, keep it with its RecordedResult
    iff the two runs produced identical results; drop it otherwise. The surviving
    ``(index, call_text, RecordedResult)`` set, in index order, plus the dropped
    count, is the Recording (Req 4.2, 4.3, 4.4).
    """
    kept: list[tuple[int, str, RecordedResult]] = []
    dropped = 0
    for index in sorted(set(run_a) | set(run_b)):
        a = run_a.get(index)
        b = run_b.get(index)
        if a is not None and b is not None and a == b:
            kept.append((index, calls.get(index, ""), a))
        else:
            dropped += 1
    return Recording(module_name=module_name, kept_calls=tuple(kept),
                     dropped_count=dropped)


# The in-container driver. It embeds the SAME stable-repr logic as the host
# ``stable_repr`` above (kept byte-identical in intent so Record and Replay
# compare on the same basis). It imports the target module, executes each call
# line in index order inside a try/except the DRIVER owns (never the
# Call_Script), and prints one JSON row per call keyed by index. It makes no
# comparison and no verdict; all package code runs here, in the container.
DRIVER_SOURCE = r'''
import json, re, sys

_ADDR_RE = re.compile(r"(?<= at 0x)[0-9A-Fa-f]+")


def _shape_exc(exc):
    return type(exc).__name__ + ": " + str(exc)


def stable_repr(value):
    if isinstance(value, (set, frozenset)):
        try:
            inner = sorted(stable_repr(v) for v in value)
        except Exception as exc:
            return _shape_exc(exc)
        if isinstance(value, frozenset):
            body = ("{" + ", ".join(inner) + "}") if inner else "set()"
            return "frozenset(" + body + ")"
        return ("{" + ", ".join(inner) + "}") if inner else "set()"
    if isinstance(value, dict):
        try:
            items = sorted((stable_repr(k), stable_repr(v)) for k, v in value.items())
        except Exception as exc:
            return _shape_exc(exc)
        return "{" + ", ".join(k + ": " + v for k, v in items) + "}"
    try:
        raw = repr(value)
    except Exception as exc:
        return _shape_exc(exc)
    return _ADDR_RE.sub("ADDR", raw)


def _emit(index, kind, text):
    sys.stdout.write("===CALL===" + json.dumps(
        {"index": index, "kind": kind, "result": text}) + "\n")


CALLS = __CALLS_JSON__
import importlib
mod = importlib.import_module(__MODULE_NAME__)
ns = {__MODULE_NAME__: mod}
# Also expose the module under the bare name used in the rendered call lines.
ns[mod.__name__.split(".")[0]] = importlib.import_module(mod.__name__.split(".")[0])
for sub in __IMPORTS_JSON__:
    try:
        importlib.import_module(sub)  # binds pkg.sub; a failure shows in the calls
    except Exception:
        pass
for item in CALLS:
    index = item["index"]
    line = item["text"]
    try:
        value = eval(line, ns, ns)
        _emit(index, "value", stable_repr(value))
    except Exception as exc:
        _emit(index, "raised", _shape_exc(exc))
sys.stdout.write("===DRIVER_DONE===\n")
'''


def build_driver_script(script: CallScript) -> str:
    """Render the in-container driver source for a validated Call_Script."""
    calls_json = json.dumps([{"index": c.index, "text": c.text}
                             for c in script.calls])
    return (DRIVER_SOURCE
            .replace("__CALLS_JSON__", calls_json)
            .replace("__IMPORTS_JSON__", json.dumps(list(script.imports)))
            .replace("__MODULE_NAME__", json.dumps(script.module_name)))


def _parse_driver_output(out: str) -> dict[int, RecordedResult]:
    """Parse ``===CALL===`` JSON rows into an index -> RecordedResult map."""
    results: dict[int, RecordedResult] = {}
    for line in out.splitlines():
        if not line.startswith("===CALL==="):
            continue
        row = json.loads(line.removeprefix("===CALL==="))
        results[int(row["index"])] = RecordedResult(
            kind=str(row["kind"]), repr=str(row["result"]))
    return results


_LADDER = r'''try_install() {
  rm -rf /tmp/venv
  echo "== attempt mode=$1 cutoff=$2" >> /tmp/rec-install.log
  ex=""; [ -n "$2" ] && ex="--exclude-newer=$2"
  if [ "$1" = noiso ]; then
    uv venv -q --seed --python /usr/local/bin/python3.8 /tmp/venv >> /tmp/rec-install.log 2>&1 &&
    VIRTUAL_ENV=/tmp/venv uv pip install --no-build-isolation $ex "$sd" >> /tmp/rec-install.log 2>&1
  else
    uv venv -q --python /usr/local/bin/python3.8 /tmp/venv >> /tmp/rec-install.log 2>&1 &&
    VIRTUAL_ENV=/tmp/venv uv pip install $ex "$sd" >> /tmp/rec-install.log 2>&1
  fi
}
{ __RUNGS__; } || { echo '===INSTALLFAIL==='; tail -n 40 /tmp/rec-install.log; exit 32; }
export PATH=/tmp/venv/bin:$PATH
'''


def install_ladder(release_date: str) -> str:
    """Shell that installs the sdist as of the release date, first success wins:
    with build isolation; without it (old setup.py builds need the era's
    setuptools); and for pre-2020 releases a 2020-01-01 cutoff (older
    dependencies often have no cp38 wheel). The same ladder the funnel's
    behavior-candidate check (probe/funnel/era.py) used to accept the package.
    Both Record runs get the identical ladder, so they install identically.
    The installed env's python is first on PATH for the driver."""
    rungs = ["try_install iso '%s'" % release_date, "try_install noiso '%s'" % release_date]
    if release_date and release_date[:10] < "2020-01-01":
        rungs.append("try_install noiso '2020-01-01T23:59:59Z'")
    return _LADDER.replace("__RUNGS__", " || ".join(rungs))


def _record_once(script: CallScript, work, release_date: str, sdist_rel: str,
                 name: str) -> dict[int, RecordedResult]:
    """Run the driver once in the Record_Sandbox; return per-call results."""
    driver = build_driver_script(script)
    # Install the sdist with uv as of the release date, then run the driver.
    container_script = (
        "set -u\n"
        'sd=$(find /work/src -mindepth 1 -maxdepth 1 -type d | head -n1)\n'
        '[ -n "$sd" ] || { echo "===NO_SDIST==="; exit 33; }\n'
        + install_ladder(release_date) +
        "cat > /tmp/driver.py <<'DRIVEREOF'\n"
        + driver +
        "\nDRIVEREOF\n"
        "python /tmp/driver.py\n")
    code, out = _run(_container_cmd(RECORD_IMAGE, work, name, container_script),
                     TEST_TIMEOUT_S, name)
    if "===DRIVER_DONE===" not in out:
        raise SandboxError(
            f"Record_Sandbox driver did not complete (exit {code}):\n{out[-1200:]}")
    return _parse_driver_output(out)


def record_oracle(script: CallScript, tree, ctx: dict, release_date: str,
                  name: str) -> Recording:
    """Record the script twice in the Record_Sandbox and filter nondeterminism.

    Builds the ``python:3.8-slim`` image if needed, runs the validated driver
    twice under the identical ``--exclude-newer`` pin and the standard hardening
    (via ``_container_cmd``/``_run``), then applies the nondeterminism filter so
    only calls reproducible across both runs survive into the Recording (Req 3,
    4). All package code runs in the container; the host never runs it.
    """
    ensure_record_image()
    work = ctx["work"]
    sdist_rel = ""
    run_a = _record_once(script, work, release_date, sdist_rel, name + "-r1")
    run_b = _record_once(script, work, release_date, sdist_rel, name + "-r2")
    calls = {c.index: c.text for c in script.calls}
    return nondeterminism_filter(script.module_name, run_a, run_b, calls)
