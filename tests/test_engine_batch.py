"""Engine support for batch runs: work dirs outside the repo, and a
packages.json index that survives parallel `necro revive` processes."""
import json
import subprocess
import sys
from pathlib import Path

from engine import runner

REPO = Path(__file__).resolve().parents[1]


def test_work_dir_defaults_to_the_run_folder(monkeypatch):
    monkeypatch.delenv("NECRO_WORK_ROOT", raising=False)
    assert runner.work_dir("r1") == runner.RUNS_DIR / "r1" / "work"


def test_work_dir_honours_necro_work_root(monkeypatch, tmp_path):
    monkeypatch.setenv("NECRO_WORK_ROOT", str(tmp_path))
    assert runner.work_dir("r1") == tmp_path / "r1"


WRITER = """
import sys
from pathlib import Path
import engine.events as events
events._RUNS = Path(sys.argv[1])
for i in range(15):
    events.update_packages_index("p%s-%d" % (sys.argv[2], i), "1.0", "env", "failed", "r")
"""


def test_parallel_index_updates_keep_every_entry(tmp_path):
    procs = [subprocess.Popen([sys.executable, "-c", WRITER, str(tmp_path), str(n)],
                              cwd=REPO) for n in range(6)]
    assert [p.wait(timeout=120) for p in procs] == [0] * 6
    entries = json.loads((tmp_path / "packages.json").read_text(encoding="utf-8"))
    assert len({e["name"] for e in entries}) == 90
    assert not list(tmp_path.glob("packages.json.*")), "lock/temp file left behind"
