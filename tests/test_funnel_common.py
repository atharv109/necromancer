"""probe/funnel/common.py helpers (Docker-free)."""

import os
import stat
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "probe" / "funnel"))

from common import rmtree_force


def test_rmtree_force_removes_read_only_git_pack(tmp_path):
    # git writes pack files read-only; plain shutil.rmtree fails on Windows.
    pack = tmp_path / "work" / "src" / "repo" / ".git" / "objects" / "pack" / "pack-1.pack"
    pack.parent.mkdir(parents=True)
    pack.write_bytes(b"x")
    os.chmod(pack, stat.S_IREAD)
    rmtree_force(tmp_path / "work")
    assert not (tmp_path / "work").exists()


def test_rmtree_force_ignores_missing_dir(tmp_path):
    rmtree_force(tmp_path / "nope")
