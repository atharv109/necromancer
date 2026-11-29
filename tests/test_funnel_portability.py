import os
import subprocess
import sys
from pathlib import Path

FUNNEL = Path(__file__).resolve().parents[1] / "probe" / "funnel"
sys.path.insert(0, str(FUNNEL))

import has_tests


def test_cache_env_is_used(tmp_path):
    env = os.environ.copy()
    env["NECRO_CACHE"] = str(tmp_path)
    got = subprocess.check_output(
        [sys.executable, "-c", "import common; print(common.CACHE)"],
        cwd=FUNNEL, env=env, text=True)
    assert Path(got.strip()) == tmp_path


def test_partition_guard_allows_only_offset_or_transient():
    pool = [{"name": name} for name in ("old", "retry", "done", "bluesnow", "next")]
    done = [{"name": "done"}]
    transient = [{"name": "retry"}]
    rows = list(has_tests.eligible_rows(pool, done, transient, offset=3))
    assert [row["name"] for row in rows] == ["retry", "bluesnow", "next"]


def test_transient_retry_cap_skips_three_but_retries_two():
    pool = [{"name": name} for name in ("capped", "retry")]
    transient = ([{"name": "capped"}] * 3) + ([{"name": "retry"}] * 2)
    rows = list(has_tests.eligible_rows(pool, [], transient))
    assert [row["name"] for row in rows] == ["retry"]
