"""Replay stage: re-run the kept calls on Python 3.13 (Req 5).

After the engine's migration rules have modernized the source, executes the same
validated Call_Script inside the Replay_Sandbox (``python:3.13-slim`` under the
standard hardening), replaying only the Kept_Calls with the identical driver and
``stable_repr`` used by Record. Each kept call is marked a Behavior_Match only
when its replayed result equals its recorded result. The host never runs package
code. This module is not a migration rule and defines no RULE_ID.
"""
from __future__ import annotations

import engine.sandbox as sandbox
from engine.sandbox import IMAGE, SandboxError, _container_cmd, _run

from .compare import results_match
from .model import Call, CallScript, RecordedResult, Recording, ReplayedCall
from .record import build_driver_script, _parse_driver_output

TEST_TIMEOUT_S = sandbox.TEST_TIMEOUT_S


def _kept_subscript(script: CallScript, recording: Recording) -> CallScript:
    """A CallScript containing only the Recording's Kept_Calls, in index order.

    Replay runs the SAME call lines, but only the kept indices (Req 5.2, 5.3).
    """
    kept_indices = {index for index, _call, _res in recording.kept_calls}
    kept_calls = tuple(c for c in script.calls if c.index in kept_indices)
    text = "\n".join(c.text for c in kept_calls)
    return CallScript(module_name=script.module_name, calls=kept_calls,
                      text=text + ("\n" if kept_calls else ""),
                      imports=script.imports)


def replay(script: CallScript, recording: Recording, tree, ctx: dict,
           name: str) -> list[ReplayedCall]:
    """Replay the kept calls on 3.13 and compare to the recording (Req 5).

    Executes the identical in-container driver over only the Kept_Calls inside
    ``python:3.13-slim`` under the standard hardening, produces each
    Replayed_Result with the identical ``stable_repr`` (via the shared driver),
    and marks the call matched iff the replayed result equals the recorded one
    (Req 5.4). All package code runs in the container; the host never runs it
    (Req 5.5). The migration rules have already modernized the source before this
    is called (Req 5.1).
    """
    kept_script = _kept_subscript(script, recording)
    recorded_by_index = {index: res for index, _call, res in recording.kept_calls}
    if not kept_script.calls:
        return []
    driver = build_driver_script(kept_script)
    work = ctx["work"]
    container_script = (
        "set -u\n"
        'sd=$(find /work/src -mindepth 1 -maxdepth 1 -type d | head -n1)\n'
        '[ -n "$sd" ] || { echo "===NO_SDIST==="; exit 33; }\n'
        'pip install --user "$sd" > /tmp/replay-install.log 2>&1 '
        "|| { echo '===INSTALLFAIL==='; tail -n 40 /tmp/replay-install.log; exit 32; }\n"
        "cat > /tmp/driver.py <<'DRIVEREOF'\n"
        + driver +
        "\nDRIVEREOF\n"
        "python /tmp/driver.py\n")
    code, out = _run(_container_cmd(IMAGE, work, name, container_script),
                     TEST_TIMEOUT_S, name)
    if "===DRIVER_DONE===" not in out:
        raise SandboxError(
            f"Replay_Sandbox driver did not complete (exit {code}):\n{out[-1200:]}")
    replayed = _parse_driver_output(out)
    out_calls: list[ReplayedCall] = []
    for index, _call, recorded in recording.kept_calls:
        rep = replayed.get(index)
        if rep is None:
            # The kept call produced no row on replay: treat as a non-match with
            # an explicit marker so the mismatch is reported, never silently
            # dropped.
            rep = RecordedResult(kind="raised", repr="MissingReplay: no result row")
        out_calls.append(ReplayedCall(
            index=index, recorded=recorded, replayed=rep,
            matched=results_match(recorded, rep)))
    return out_calls
