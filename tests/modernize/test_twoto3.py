"""EDGE + INTEGRATION + SMOKE tests for the Two_To_Three (2to3) path.

Covers the Docker-backed 2to3 fixer path of the Test Modernizer tier
(task 5.3 of .kiro/specs/t001-test-modernizer/):

- EDGE      — requesting a fixer outside ``FIXER_SUBSET`` raises
              ``ModernizeError`` / ``SandboxError`` and changes nothing
              (Req 4.4). No Docker required.
- INTEGRATION
    - a simulated container failure surfaces as ``ModernizeError`` with no
      change to the live source (Req 12.2). No Docker required — the sandbox
      invocation is monkeypatched to raise ``SandboxError``.
    - one representative Python 2 snippet is converted by the real container
      path and only the subset fixers are passed (Req 4.2). Requires Docker,
      skipped cleanly when Docker is unavailable.
- SMOKE     — the command the sandbox builds targets ``python:3.12-slim`` and
              runs ``lib2to3`` in-container with only the subset fixers; no host
              ``lib2to3`` invocation path exists (Req 4.3). No Docker required —
              the built command is inspected without running a container.

These tests only read/patch ``engine.modernize.twoto3`` and
``engine.sandbox``; they never edit engine code.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import engine.sandbox as sandbox
from engine.modernize import ModernizeError
from engine.modernize import twoto3
from engine.modernize.twoto3 import FIXER_SUBSET, _validate_fixers, run_2to3_subset


# --------------------------------------------------------------------------- #
# Docker availability gate (so the real-container integration test skips
# cleanly on hosts without Docker).
# --------------------------------------------------------------------------- #
def _docker_available() -> bool:
    """True iff a ``docker`` CLI is on PATH and its daemon answers."""
    if shutil.which("docker") is None:
        return False
    try:
        proc = subprocess.run(
            ["docker", "info"], capture_output=True, timeout=30
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return proc.returncode == 0


docker_required = pytest.mark.skipif(
    not _docker_available(),
    reason="Docker is not available; the 2to3 container integration test is skipped",
)


PY2_SNIPPET = (
    "import unittest\n"
    "\n"
    "\n"
    "class T(unittest.TestCase):\n"
    "    def test_it(self):\n"
    "        print 'hello'\n"
    "        self.assertEqual(1, 1)\n"
)


# --------------------------------------------------------------------------- #
# EDGE — a fixer outside FIXER_SUBSET is refused and changes nothing (Req 4.4)
# --------------------------------------------------------------------------- #
def test_validate_fixers_accepts_the_closed_subset():
    """The exact closed subset validates without raising."""
    assert _validate_fixers(FIXER_SUBSET) is None


def test_validate_fixers_rejects_a_name_outside_the_subset():
    """A single out-of-subset fixer makes the whole request illegal (Req 4.4)."""
    with pytest.raises(ModernizeError) as excinfo:
        _validate_fixers(FIXER_SUBSET + ("exec",))
    # The error names the offending fixer and makes no change.
    assert "exec" in str(excinfo.value)


def test_validate_fixers_rejects_even_one_bad_name():
    """Even when only an illegal name is requested, it is refused (Req 4.4)."""
    with pytest.raises(ModernizeError):
        _validate_fixers(("not_a_real_fixer",))


def test_sandbox_rejects_fixer_with_shell_metacharacters_without_running():
    """The sandbox guard refuses a malformed fixer name before any container
    runs, so nothing changes (defense in depth behind Req 4.4)."""
    with pytest.raises(sandbox.SandboxError):
        sandbox.run_2to3_fixers(Path("."), ["print; rm -rf /"], "necro-edge")


# --------------------------------------------------------------------------- #
# INTEGRATION — simulated container failure raises ModernizeError, no change
# (Req 12.2). No Docker required: sandbox.run_2to3_fixers is monkeypatched.
# --------------------------------------------------------------------------- #
def test_container_failure_raises_modernize_error_and_changes_nothing(
    tmp_path, monkeypatch
):
    """A SandboxError from the container surfaces as ModernizeError and leaves
    the caller's input texts untouched (Req 12.2)."""

    def _boom(src_dir, fixers, name):
        raise sandbox.SandboxError("2to3 fixer run failed (exit 1): boom")

    monkeypatch.setattr(sandbox, "run_2to3_fixers", _boom)

    texts = {"tests/test_mod.py": PY2_SNIPPET}
    texts_before = dict(texts)

    with pytest.raises(ModernizeError) as excinfo:
        run_2to3_subset(texts, tmp_path, "necro-fail")

    # Loud, descriptive message; wraps the underlying sandbox error.
    assert "2to3 container run failed" in str(excinfo.value)
    assert isinstance(excinfo.value.__cause__, sandbox.SandboxError)

    # The input mapping is unchanged, and the live work dir holds no converted
    # test file (only the throwaway scratch copy ever existed).
    assert texts == texts_before
    assert not list(tmp_path.glob("tests/**/*.py"))


def test_container_failure_does_not_touch_a_live_source_tree(tmp_path, monkeypatch):
    """The live source tree (outside the scratch dir) is never written even when
    the container fails (Req 12.2)."""
    live = tmp_path / "live"
    live.mkdir()
    live_test = live / "test_mod.py"
    live_test.write_text(PY2_SNIPPET, encoding="utf-8", newline="")
    before_bytes = live_test.read_bytes()

    def _boom(src_dir, fixers, name):
        raise sandbox.SandboxError("container cannot run")

    monkeypatch.setattr(sandbox, "run_2to3_fixers", _boom)

    work = tmp_path / "work"
    work.mkdir()
    with pytest.raises(ModernizeError):
        run_2to3_subset({"test_mod.py": PY2_SNIPPET}, work, "necro-live")

    assert live_test.read_bytes() == before_bytes


def test_run_2to3_subset_passes_only_subset_fixers_to_the_sandbox(
    tmp_path, monkeypatch
):
    """The public path requests exactly FIXER_SUBSET and nothing else (Req 4.2).

    A fake sandbox captures the fixers argument; it also simulates the in-place
    conversion so the read-back path is exercised without Docker."""
    captured: dict[str, object] = {}

    def _fake(src_dir, fixers, name):
        captured["fixers"] = tuple(fixers)
        captured["name"] = name
        # Simulate 2to3 converting the one py2 line in place.
        for py in Path(src_dir).rglob("*.py"):
            txt = py.read_text(encoding="utf-8")
            py.write_text(
                txt.replace("print 'hello'", "print('hello')"),
                encoding="utf-8",
                newline="",
            )

    monkeypatch.setattr(sandbox, "run_2to3_fixers", _fake)

    out = run_2to3_subset({"tests/test_mod.py": PY2_SNIPPET}, tmp_path, "necro-subset")

    assert captured["fixers"] == tuple(FIXER_SUBSET)
    assert "print('hello')" in out["tests/test_mod.py"]
    assert "print 'hello'" not in out["tests/test_mod.py"]


# --------------------------------------------------------------------------- #
# SMOKE — the built command targets python:3.12-slim and runs lib2to3
# in-container with only the subset fixers; no host lib2to3 path (Req 4.3).
# --------------------------------------------------------------------------- #
def test_built_command_targets_python_312_slim_and_lib2to3(monkeypatch):
    """Inspect the command the sandbox builds without running a container."""
    captured: dict[str, object] = {}

    def _fake_run(args, timeout_s, name):
        captured["args"] = list(args)
        # The real _run parses stdout for the DONE marker; emit it so
        # run_2to3_fixers does not raise.
        return 0, "===TWOTO3_DONE===\n"

    monkeypatch.setattr(sandbox, "_run", _fake_run)

    sandbox.run_2to3_fixers(Path("/work/scratch"), FIXER_SUBSET, "necro-smoke")

    args = captured["args"]
    # The 2to3 container targets python:3.12-slim.
    assert sandbox.TWOTO3_IMAGE == "python:3.12-slim"
    assert "python:3.12-slim" in args

    # It is a `docker run` invocation under the standard sandbox limits.
    assert args[0] == "docker"
    assert args[1] == "run"
    assert "--memory" in args and sandbox.MEM in args
    assert "--cpus" in args and sandbox.CPUS in args
    assert "1000" in args  # --user 1000

    # The in-container script runs lib2to3, not a host converter.
    script = args[-1]
    assert "python -m lib2to3" in script
    assert "-w" in script and "-n" in script and "--no-diffs" in script


def test_built_command_passes_only_the_eight_subset_fixers(monkeypatch):
    """Every subset fixer is passed as `-f <fixer>` and no other fixer flag
    appears (Req 4.2, Req 4.3)."""
    captured: dict[str, object] = {}

    def _fake_run(args, timeout_s, name):
        captured["args"] = list(args)
        return 0, "===TWOTO3_DONE===\n"

    monkeypatch.setattr(sandbox, "_run", _fake_run)

    sandbox.run_2to3_fixers(Path("/work/scratch"), FIXER_SUBSET, "necro-smoke2")

    script = captured["args"][-1]
    for fixer in FIXER_SUBSET:
        assert f"-f {fixer}" in script
    # Exactly eight fixer flags, no more.
    assert script.count("-f ") == len(FIXER_SUBSET) == 8


def test_no_host_lib2to3_invocation_path_exists():
    """The twoto3 module never shells out on the host: its only converter path
    is through engine.sandbox (Docker). It must not import lib2to3/2to3 nor
    subprocess, so no host converter invocation path exists (Req 4.3).

    Checked structurally via the import AST (not a naive substring scan, so a
    descriptive docstring/comment mention of ``lib2to3`` is not a false
    positive)."""
    import ast

    src = Path(twoto3.__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)

    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])

    # No host converter: the module must not import lib2to3 or 2to3, and must
    # not import subprocess to shell out on the host.
    assert "lib2to3" not in imported
    assert "subprocess" not in imported

    # The only converter entry point is the sandbox container runner, so the
    # host converter path is funnelled entirely into Docker.
    assert "sandbox.run_2to3_fixers" in src


# --------------------------------------------------------------------------- #
# INTEGRATION (real container) — one py2 snippet converted by the container,
# only subset fixers passed (Req 4.2). Requires Docker.
# --------------------------------------------------------------------------- #
@docker_required
def test_real_container_converts_py2_print_statement(tmp_path):
    """A representative py2 ``print`` statement is converted to a call by the
    real python:3.12-slim container using only the subset fixers (Req 4.2)."""
    sandbox.ensure_base_image()

    out = run_2to3_subset(
        {"tests/test_mod.py": PY2_SNIPPET}, tmp_path, "necro-2to3-it"
    )

    converted = out["tests/test_mod.py"]
    # The `print` fixer (in the subset) turned the statement into a call.
    assert "print('hello')" in converted
    assert "print 'hello'" not in converted
    # The assertion and its expected literals are untouched.
    assert "self.assertEqual(1, 1)" in converted
