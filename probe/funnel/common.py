"""Shared helpers for the funnel steps: jsonl state, rate-limited fetch, disk guard."""
import json
import os
import shutil
import stat
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
HERE = REPO / "probe" / "funnel"
CACHE = Path(os.environ.get(
    "NECRO_CACHE", "C:/necro-cache" if os.name == "nt" else "~/necro-cache"
)).expanduser()
UA = "necro-funnel"
MIN_FREE = int(1.5 * 1024 ** 3)  # lead's disk floor

_lock = threading.Lock()
_next = {}
GAP = {"files.pythonhosted.org": 0.1, "codeload.github.com": 0.4}


class Transient(Exception):
    """Network trouble that says nothing about the package."""


def read_jsonl(path):
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            pass  # a line cut short by a crash: that package is simply redone
    return rows


def append_jsonl(path, row):
    with _lock:
        with path.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(row) + "\n")


def disk_low():
    CACHE.mkdir(parents=True, exist_ok=True)
    return shutil.disk_usage(CACHE).free < MIN_FREE


def open_url(url, attempts=4):
    """GET with per-host pacing. Returns a response, None on 404/410/451;
    raises Transient once retries are spent."""
    host = url.split("/")[2]
    for attempt in range(attempts):
        with _lock:
            wait = max(0.0, _next.get(host, 0) - time.monotonic())
            _next[host] = time.monotonic() + wait + GAP.get(host, 0.2)
        time.sleep(wait)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            return urllib.request.urlopen(req, timeout=60)
        except urllib.error.HTTPError as exc:
            if exc.code in (404, 410, 451):
                return None
            last = "HTTP %d" % exc.code
        except Exception as exc:
            last = repr(exc)[:200]
        if attempt < attempts - 1:
            time.sleep(3 * 2 ** attempt)
    raise Transient(last)


def fetch_bytes(url, attempts=4):
    """Whole body (retrying mid-body resets too); None if the file is gone."""
    for attempt in range(attempts):
        resp = open_url(url)
        if resp is None:
            return None
        try:
            with resp:
                return resp.read()
        except Exception as exc:
            last = repr(exc)[:200]
            time.sleep(3 * 2 ** attempt)
    raise Transient(last)


def rmtree_force(path):
    """shutil.rmtree that also deletes read-only files (git pack files on
    Windows); a missing path is fine. Other errors raise."""
    def writable(func, p, exc):
        os.chmod(p, stat.S_IWRITE)
        func(p)
    try:
        shutil.rmtree(path, onexc=writable)
    except FileNotFoundError:
        pass
