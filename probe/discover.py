#!/usr/bin/env python3
"""Probe candidate discovery for the Necromancer sweep (Kiroween 2026, Track B).

Fetches the hugovk/top-pypi-packages 30-day download dataset, then vets each
project against its PyPI JSON metadata (metadata-only HTTP, no downloads):

  (a) the latest release predates 2021-01-01
  (b) the latest release still ships an sdist (packagetype 'sdist')
  (c) no platform-specific wheels (only *-none-any wheels are tolerated)
  (d) a github.com repo URL is present in info.project_urls/home_page

Candidates already present in probe/results.jsonl (and any saved
results-trackA.jsonl / results-sweep.jsonl logs) are skipped. The survivors
between --start and --start+--limit go to probe/candidates-sweep.txt, one
plain name per line. Every fetched verdict is cached in
probe/sweep-pypi-meta.json so later tranches (higher --start) reuse the
network results.

Fail-closed: any JSON/network error simply skips the package.

Usage (host, stdlib-only so -I is safe):
    uv run python -I probe/discover.py [--limit 150] [--start 0]

Post-processing the sweep results (adds repo_url from the cached metadata):
    uv run python -I probe/discover.py --enrich probe/results-sweep.jsonl
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

PROBE_DIR = Path(__file__).resolve().parent
DATASET_URL = ("https://hugovk.github.io/top-pypi-packages/"
               "top-pypi-packages-30-days.json")
PYPI_JSON_URL = "https://pypi.org/pypi/{name}/json"

CUTOFF = "2021-01-01T00:00:00"
THROTTLE_S = 0.3
FETCH_TIMEOUT_S = 20

OUT_FILE = PROBE_DIR / "candidates-sweep.txt"
META_FILE = PROBE_DIR / "sweep-pypi-meta.json"
RESULTS = PROBE_DIR / "results.jsonl"

# Substrings that make a wheel filename platform-specific. (The platform-tag
# check in platform_wheel() catches these too; the list is belt-and-braces.)
FORBIDDEN_WHEEL_TAGS = ("manylinux", "musllinux", "macosx", "win32",
                        "win_amd64", "abi3")


def fetch_json(url: str, attempts: int = 3):
    """GET + parse JSON, with retries on transient connection errors.

    Returns ("data", obj) on success, ("http", code) on a definitive HTTP
    error (e.g. 404 = removed from PyPI), or ("error", detail) after the
    last transient failure (resets/timeouts). Never raises.
    """
    detail = "?"
    for i in range(attempts):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "necromancer-probe-discover/1.0"})
            with urllib.request.urlopen(req, timeout=FETCH_TIMEOUT_S) as resp:
                return ("data", json.loads(resp.read().decode("utf-8",
                                                          errors="replace")))
        except urllib.error.HTTPError as exc:
            return ("http", exc.code)
        except Exception as exc:  # noqa: BLE001 - transient, retry
            detail = f"{type(exc).__name__}: {exc}"[:120]
            time.sleep(1.2 * (i + 1))
    return ("error", detail)


def platform_wheel(filename: str) -> bool:
    """True if a wheel filename is platform-specific (not *-none-any)."""
    lf = filename.lower()
    if not lf.endswith(".whl"):
        return False
    if any(tag in lf for tag in FORBIDDEN_WHEEL_TAGS):
        return True
    # <dist>-<ver>-<python>-<abi>-<platform>.whl ; platform is the last tag
    parts = lf[:-4].split("-")
    return len(parts) >= 2 and parts[-1] != "none-any"


def find_github(info: dict) -> str:
    cand = list((info.get("project_urls") or {}).values())
    hp = info.get("home_page")
    if hp:
        cand.append(hp)
    for u in cand:
        if isinstance(u, str) and "github.com" in u.lower():
            return u.strip().rstrip("/").removesuffix(".git")
    return ""


def vet(name: str, result) -> dict:
    """Apply fetch-classification and filters (a)-(d) to one PyPI payload."""
    rec = {"name": name, "accepted": False, "reason": "", "repo_url": "",
           "version": "", "upload": ""}
    kind, payload = result
    if kind == "http":
        rec["reason"] = f"fetch: HTTP {payload}"
        return rec
    if kind == "error":
        rec["reason"] = f"fetch: {payload}"
        return rec
    d = payload
    if not isinstance(d, dict) or not isinstance(d.get("info"), dict) \
            or not d.get("urls"):
        rec["reason"] = "empty metadata"
        return rec
    info, urls = d["info"], d["urls"]

    times = [u.get("upload_time") or "" for u in urls if u.get("upload_time")]
    if not times:
        rec["reason"] = "no upload timestamps"
        return rec
    latest = max(times)[:19]
    rec["upload"] = latest
    if latest >= CUTOFF:
        rec["reason"] = f"latest release {latest[:10]} >= 2021-01-01"
        return rec

    if not any(u.get("packagetype") == "sdist" for u in urls):
        rec["reason"] = "latest release has no sdist"
        return rec

    if any(platform_wheel(u.get("filename", "") or "") for u in urls):
        rec["reason"] = "platform-specific wheels present"
        return rec

    repo = find_github(info)
    if not repo:
        rec["reason"] = "no github.com repo URL"
        return rec

    rec["repo_url"] = repo
    rec["version"] = str(info.get("version") or "")
    rec["accepted"] = True
    rec["reason"] = "ok"
    return rec


def load_skip_names() -> set:
    """Names already probed anywhere we know about (skip malformed lines)."""
    skip = set()
    for fn in (RESULTS, PROBE_DIR / "results-trackA.jsonl",
               PROBE_DIR / "results-sweep.jsonl"):
        if not fn.exists():
            continue
        for ln in fn.read_text(encoding="utf-8", errors="replace").splitlines():
            ln = ln.strip()
            if not ln:
                continue
            try:
                skip.add(json.loads(ln)["name"])
            except Exception:
                continue
    return skip


def load_meta() -> dict:
    if META_FILE.exists():
        try:
            return json.loads(META_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def save_meta(meta: dict) -> None:
    try:
        META_FILE.write_text(
            json.dumps(meta, indent=1, sort_keys=True), encoding="utf-8")
    except Exception as exc:  # cache is an optimization, never fatal
        print(f"[meta] save failed: {exc}", file=sys.stderr)


def run_discovery(limit: int, start: int) -> None:
    meta = load_meta()
    skip = load_skip_names()
    print(f"skip list: {len(skip)} already-probed names", file=sys.stderr)

    # Download once, cache locally: resumes never re-fetch the ~7MB dataset.
    dataset_cache = PROBE_DIR / "sweep-dataset.json"
    names = []
    if dataset_cache.exists():
        try:
            dataset = json.loads(dataset_cache.read_text(encoding="utf-8",
                                                         errors="replace"))
            if isinstance(dataset, dict):
                names = [r["project"] for r in dataset.get("rows", [])
                         if isinstance(r, dict) and r.get("project")]
        except Exception:
            names = []
    if not names:
        kind, dataset = fetch_json(DATASET_URL, attempts=5)
        if kind == "data" and isinstance(dataset, dict):
            names = [r["project"] for r in dataset.get("rows", [])
                     if isinstance(r, dict) and r.get("project")]
            if names:
                dataset_cache.write_text(json.dumps(dataset),
                                         encoding="utf-8")
    if not names:
        sys.exit("fatal: could not load top-pypi-packages dataset")

    selected = []   # accepted names, in dataset order
    fetched = fails = 0
    for n in names:
        if n in skip:
            continue
        rec_meta = meta.get(n)
        reason = (rec_meta or {}).get("reason", "")
        # "fetch: HTTP 404" is definitive (package removed); other fetch
        # errors are transient and retried on a later run.
        retryable = reason.startswith("fetch:") and "HTTP 404" not in reason
        if not rec_meta or retryable:
            fetched += 1
            meta[n] = vet(n, fetch_json(PYPI_JSON_URL.format(name=n)))
            save_meta(meta)
            time.sleep(THROTTLE_S)
            if meta[n]["reason"].startswith("fetch"):
                fails += 1
            if fetched % 50 == 0:
                print(f"[scan] {fetched} fetched, {len(selected)} accepted"
                      f" (fetch-fails: {fails})", file=sys.stderr)
        rec = meta[n]
        if rec.get("accepted") and n not in selected:
            selected.append(n)
            if len(selected) >= start + limit:
                break

    chosen = selected[start:start + limit]
    OUT_FILE.write_text("\n".join(chosen) + "\n", encoding="utf-8")
    last_idx = names.index(chosen[-1]) if chosen else 0
    print(f"[done] accepted {len(selected)} (+{start} skipped by --start);"
          f" wrote {len(chosen)} names to {OUT_FILE.name};"
          f" dataset scanned up to index {last_idx}/{len(names)}",
          file=sys.stderr)


def enrich(results_file: Path) -> None:
    meta = load_meta()
    rows = []
    for ln in results_file.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        row = json.loads(ln)
        rec = meta.get(row.get("name"), {})
        row["repo_url"] = rec.get("repo_url", "") if rec.get("accepted") else ""
        rows.append(row)
    results_file.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
        encoding="utf-8")
    with_url = sum(1 for r in rows if r["repo_url"])
    print(f"[enrich] repo_url set: {with_url}/{len(rows)} rows",
          file=sys.stderr)


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Necromancer Track B probe candidate discovery")
    ap.add_argument("--limit", type=int, default=150,
                    help="how many candidate names to write (default 150)")
    ap.add_argument("--start", type=int, default=0,
                    help="skip the first N accepted candidates (tranche 2+)")
    ap.add_argument("--enrich", metavar="RESULTS_JSONL",
                    help="add repo_url to each row of the given results file")
    args = ap.parse_args()

    if args.enrich:
        enrich(Path(args.enrich))
    else:
        run_discovery(args.limit, args.start)


if __name__ == "__main__":
    main()

# ---------------------------------------------------------------------------
# VERIFY B spot-checks (sweep run, 2026-11-25; 134 candidates, results in
# probe/results-sweep.jsonl, raw container output in probe/logs/<name>.log)
#
# 1. fixable — metaphone 0.6 (log: metaphone.log)
#    Log evidence: ===SDIST===Metaphone-0.6.tar.gz, install clean, pytest
#    "1 failed in 0.04s". Row matches: F=1, first_error "AttributeError:
#    'MetaphoneTestCase' object has no attribute 'assertEquals'".
#    FINDING/NUANCE: the failing frame is metaphone/tests/test_metaphone.py:
#    121 — the breakage (assertEquals removed in Python 3.12) lives in the
#    package's own TEST file, but the categorizer reported it policy-clean.
#    Cause: a runtime failure inside a test method does not hit the
#    "path.py:N: in <module>" import-frame pattern, so owner_file stays
#    empty and the tests/? policy check never fires. Engine consumers
#    picking day-one revive targets should treat metaphone's single failure
#    as test-file-owned, i.e. policy-blocked.
#
# 2. no_tests — ratelimit 2.2.1 (log: ratelimit.log)
#    Log evidence: all install stages OK, pytest prints "no tests ran",
#    exit 5. Row matches: category no_tests, has_tests false.
#
# 3. already_works — odfpy 1.4.1 (log: odfpy.log)
#    Log evidence: install clean, pytest "115 passed, 1 skipped in 1.27s",
#    exit 0. Row matches: already_works, P=115.
#
# Sweep totals: 134 rows, 9 fixable (1 policy_blocker: flask-basicauth,
# flask.ext import inside its test file), 8 policy-clean fixable, 29 env,
# 9 already_works, 87 no_tests. Goal was >=15 policy-clean fixable; the
# filter pool from the 30-day top-4000 dataset was exhausted at 134
# accepted (2021+ releases dominate the rest; ~620 packages had metadata
#
# NOTE on log-name collision: Track A's candidates and this sweep share
# "Flask-Testing"/"flask-testing"; on Windows both spellings map to one log
# file, so the sweep run overwrote probe/logs/Flask-Testing.log. Track A's
# log was restored from git HEAD; the sweep run's own evidence is preserved
# at probe/logs/sweep-Flask-Testing.log (the results-sweep.jsonl row for
# flask-testing refers to that copy). Flask-Script.log was byte-identical
# in both runs, so no copy was needed. On Linux/case-sensitive filesystems
# this collision does not occur.
# ---------------------------------------------------------------------------
