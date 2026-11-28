"""Smoke / example tests for the Record and Replay container wiring.

SMOKE (c001 tasks 5.5, 6.2): ensure_record_image targets a python:3.8-slim
image; the built Record and Replay commands carry the standard hardening args
(--user 1000, --memory 2g, --cpus 1, HOME=/tmp, only the work-folder mount) and
the Record command carries the --exclude-newer release-date pin.
EXAMPLE: Record and Replay route execution only through the container runner,
never a host import.
"""
from __future__ import annotations

import engine.behavior.record as record
import engine.behavior.replay as replay
import engine.behavior.sandbox38 as sandbox38
from engine.behavior.model import Call, CallScript, RecordedResult, Recording
from engine.sandbox import IMAGE, _container_cmd


def _script(n=1):
    calls = tuple(Call(index=i + 1, text=f"pkg.f{i}()") for i in range(n))
    return CallScript(module_name="pkg", calls=calls,
                      text="\n".join(c.text for c in calls) + "\n")


def _hardening_ok(cmd):
    assert cmd[0] == "docker" and cmd[1] == "run"
    assert "--memory" in cmd and cmd[cmd.index("--memory") + 1] == "2g"
    assert "--cpus" in cmd and cmd[cmd.index("--cpus") + 1] == "1"
    assert "--user" in cmd and cmd[cmd.index("--user") + 1] == "1000"
    env = cmd[cmd.index("-e") + 1]
    assert env == "HOME=/tmp"
    # Only the work folder is mounted (exactly one -v, to /work).
    assert cmd.count("-v") == 1
    mount = cmd[cmd.index("-v") + 1]
    assert mount.endswith(":/work")


def test_ensure_record_image_targets_python38(monkeypatch):
    built = {}

    def fake_build(image_name, build_input):
        built["image"] = image_name
        built["input"] = build_input

    monkeypatch.setattr(sandbox38, "_build_image_if_missing", fake_build)
    sandbox38.ensure_record_image()
    assert built["image"] == "necro-uv38:3.8"
    assert "python:3.8-slim" in built["input"]
    assert "uv" in built["input"]


def test_record_command_carries_hardening_and_exclude_newer(monkeypatch, tmp_path):
    monkeypatch.setattr(record, "ensure_record_image", lambda: None)
    captured = {}

    def fake_run(args, timeout_s, name):
        captured["args"] = args
        # Return a well-formed driver output so _record_once parses cleanly.
        return 0, ('===CALL==={"index": 1, "kind": "value", "result": "1"}\n'
                   "===DRIVER_DONE===\n")

    monkeypatch.setattr(record, "_run", fake_run)
    monkeypatch.setattr(record, "_container_cmd", _container_cmd)
    ctx = {"work": tmp_path}
    record.record_oracle(_script(), object(), ctx, "2020-01-01T00:00:00Z",
                         "necro-rec")
    cmd = captured["args"]
    _hardening_ok(cmd)
    assert cmd[cmd.index("sh") + 1] == "-c"
    container_script = cmd[-1]
    assert "python:3.8" not in container_script  # image is in the cmd, not script
    assert sandbox38.RECORD_IMAGE in cmd
    assert "try_install iso '2020-01-01T00:00:00Z'" in container_script
    assert "--exclude-newer=$2" in container_script
    # Execution routes only through the container runner (no host import).
    assert "python /tmp/driver.py" in container_script


def test_replay_command_targets_313_under_hardening(monkeypatch, tmp_path):
    captured = {}

    def fake_run(args, timeout_s, name):
        captured["args"] = args
        return 0, ('===CALL==={"index": 1, "kind": "value", "result": "1"}\n'
                   "===DRIVER_DONE===\n")

    monkeypatch.setattr(replay, "_run", fake_run)
    monkeypatch.setattr(replay, "_container_cmd", _container_cmd)
    rec = Recording(module_name="pkg",
                    kept_calls=((1, "pkg.f0()",
                                 RecordedResult(kind="value", repr="1")),),
                    dropped_count=0)
    ctx = {"work": tmp_path}
    replay.replay(_script(), rec, object(), ctx, "necro-rep")
    cmd = captured["args"]
    _hardening_ok(cmd)
    assert IMAGE in cmd  # python:3.13-slim, the engine's normal target
    container_script = cmd[-1]
    assert "python /tmp/driver.py" in container_script


def test_replay_runs_identical_call_text(monkeypatch, tmp_path):
    # EXAMPLE (Req 5.2): the kept-call subscript preserves the exact call text.
    script = _script(3)
    rec = Recording(
        module_name="pkg",
        kept_calls=((1, "pkg.f0()", RecordedResult(kind="value", repr="1")),
                    (3, "pkg.f2()", RecordedResult(kind="value", repr="3"))),
        dropped_count=1)
    sub = replay._kept_subscript(script, rec)
    assert [c.index for c in sub.calls] == [1, 3]
    assert [c.text for c in sub.calls] == ["pkg.f0()", "pkg.f2()"]
