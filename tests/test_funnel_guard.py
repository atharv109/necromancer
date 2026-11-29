"""probe/funnel/guard.py concurrency ladder (Docker-free)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "probe" / "funnel"))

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
