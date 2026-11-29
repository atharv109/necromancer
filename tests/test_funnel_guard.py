"""probe/funnel/guard.py concurrency ladder (Docker-free)."""

import sys
import subprocess
from pathlib import Path

FUNNEL = Path(__file__).resolve().parents[1] / "probe" / "funnel"
sys.path.insert(0, str(FUNNEL))

import guard


def gate(tmp_path):
    return guard.Gate(state=tmp_path / "level.txt", log=tmp_path / "infra.log",
                      notify=lambda m: None)


def test_infra_failures_step_down_8_4_2_1_then_stop(tmp_path, monkeypatch):
    monkeypatch.setattr(guard, "host_free_bytes", lambda: None)
    g = gate(tmp_path)
    assert g.acquire() == 8
    g.release()
    for started, after in ((8, 4), (8, 4), (4, 2), (2, 1)):
        g.infra(started, "exit 137")
        assert g.level == after
    assert (tmp_path / "level.txt").read_text() == "1"
    g.infra(1, "exit 137")
    assert g.stopped.is_set() and g.acquire() is None


def test_low_host_memory_drops_8_to_4_and_is_saved(tmp_path, monkeypatch):
    monkeypatch.setattr(guard, "host_free_bytes", lambda: 512 * 1024 ** 2)
    g = gate(tmp_path)
    assert g.acquire() == 4
    assert (tmp_path / "level.txt").read_text() == "4"
    assert guard.Gate(state=tmp_path / "level.txt", log=tmp_path / "x.log").level == 4


def test_host_free_bytes_reads_this_machine():
    free = guard.host_free_bytes()
    assert free is None or free > 0


def test_linux_memavailable_parsing(tmp_path):
    info = tmp_path / "meminfo"
    info.write_text("MemTotal: 100 kB\nMemAvailable: 4321 kB\n", encoding="ascii")
    assert guard._linux_mem_available(info) == 4321 * 1024


def test_tell_lead_without_hc_only_logs(monkeypatch, capsys):
    monkeypatch.setattr(guard.shutil, "which", lambda _: None)
    monkeypatch.setattr(guard.subprocess, "run",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("ran hc")))
    guard.tell_lead("hello")
    assert "hc unavailable" in capsys.readouterr().out


def test_levels_and_start_come_from_environment(tmp_path):
    code = "import guard; print(guard.LEVELS, guard.START, guard.TIGHT_LEVEL, int(guard.MIN_HOST_FREE/1024**3))"
    env = __import__("os").environ.copy()
    env.update(NECRO_LEVELS="24,12,8,4,2,1", NECRO_TIGHT_LEVEL="12",
               NECRO_MIN_HOST_FREE_GB="4")
    got = subprocess.check_output([sys.executable, "-c", code], cwd=FUNNEL, env=env, text=True)
    assert got.strip() == "(24, 12, 8, 4, 2, 1) 24 12 4"
