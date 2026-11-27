#!/usr/bin/env python3
"""Tranche-3 candidate discovery (prompt: 300 more, cutoff 2020-01-01).

Extends the original probe/discover.py sweep instead of editing it (that file
is a historical record). Reuses discover.py's fetch/vet/cache machinery with:

  - CUTOFF lowered to 2020-01-01T00:00:00 (stricter than the original 2021);
  - skip list widened: probe results*.jsonl + every pkg ever seen in runs/
    (packages.json name field + all events.jsonl pkg fields), case-exact;
  - cached verdicts re-judged locally under the new cutoff without refetch:
    a cached record is accepted-under-2020 only when reason == "ok" AND its
    stored upload timestamp predates 2020-01-01; anything else cached (a
    filter rejection, an upload >= 2020, or a definitive HTTP 404) stays
    rejected; transient fetch failures are retried;
  - accepted names go to probe/candidates-v3.txt (one per line, dataset
    order), never to candidates-sweep.txt.

Fail-closed: any fetch error skips the package. Fully resumable: every
verdict is cached in probe/sweep-pypi-meta.json, so re-running continues
where it stopped (only transient failures are refetched).

Usage (host, stdlib-only so -I is safe):
    uv run python -I probe/discover-v3.py [--limit 300]
"""

import argparse
import json
import sys
import time
from pathlib import Path

PROBE_DIR = Path(__file__).resolve().parent
ROOT = PROBE_DIR.parent
OUT_FILE = PROBE_DIR / "candidates-v3.txt"

CUTOFF_2020 = "2020-01-01T00:00:00"


def load_skip_names():
    """Everything probed anywhere: probe results + every engine-run pkg."""
    import discover as d
    skip = d.load_skip_names()
    pk = ROOT / "runs" / "packages.json"
    if pk.exists():
        try:
            data = json.loads(pk.read_text(encoding="utf-8"))
            if isinstance(data, list):
                skip.update(x.get("name") for x in data if isinstance(x, dict) and x.get("name"))
        except Exception:
            pass
    for ef in (ROOT / "runs").glob("*/events.jsonl"):
        for ln in ef.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                skip.add(json.loads(ln).get("pkg"))
            except Exception:
                continue
    return {s for s in skip if s}


def local_verdict(rec):
    """Judge a cached vet record under the 2020 cutoff.

    Returns "accepted", "rejected", or "refetch" (transient fetch failure
    only). A definite HTTP 404 stays rejected; real filter rejections stay
    rejected because the 2020 cutoff only shrinks the candidate set.
    """
    reason = rec.get("reason", "")
    if reason.startswith("fetch:"):
        if "HTTP 404" in reason:
            return "rejected"
        return "refetch"
    upload = rec.get("upload") or ""
    if reason == "ok" and upload and upload < CUTOFF_2020:
        return "accepted"
    return "rejected"


def main():
    import discover as d

    ap = argparse.ArgumentParser(description="Necromancer tranche-3 discovery")
    ap.add_argument("--limit", type=int, default=300)
    args = ap.parse_args()

    d.CUTOFF = CUTOFF_2020  # vet() reads the module global

    meta = d.load_meta()
    skip = load_skip_names()
    print(f"skip list: {len(skip)} already-probed names", file=sys.stderr)

    names = []
    cache = PROBE_DIR / "sweep-dataset.json"
    try:
        dataset = json.loads(cache.read_text(encoding="utf-8", errors="replace"))
        names = [r["project"] for r in dataset.get("rows", [])
                 if isinstance(r, dict) and r.get("project")]
    except Exception:
        pass
    if not names:
        sys.exit("fatal: sweep-dataset.json missing or unreadable")

    selected = []
    fetched = fails = 0
    pos = 0
    for pos, n in enumerate(names):
        if n in skip:
            continue
        rec = meta.get(n)
        if rec is None:
            fetched += 1
            meta[n] = d.vet(n, d.fetch_json(d.PYPI_JSON_URL.format(name=n)))
            d.save_meta(meta)
            time.sleep(d.THROTTLE_S)
            rec = meta[n]
            if rec["reason"].startswith("fetch"):
                fails += 1
        else:
            state = local_verdict(rec)
            if state == "rejected":
                continue
            if state == "refetch":
                fetched += 1
                meta[n] = d.vet(n, d.fetch_json(d.PYPI_JSON_URL.format(name=n)))
                d.save_meta(meta)
                time.sleep(d.THROTTLE_S)
                rec = meta[n]
                if rec["reason"].startswith("fetch"):
                    fails += 1
        if rec.get("accepted") and n not in selected:
            selected.append(n)
            if len(selected) % 25 == 0:
                print(f"[scan] {pos + 1}/{len(names)} rows; "
                      f"{len(selected)} accepted ({fetched} fetched, {fails} failed)",
                      file=sys.stderr)
        if len(selected) >= args.limit:
            break

    OUT_FILE.write_text("\n".join(selected) + ("\n" if selected else ""),
                        encoding="utf-8")
    print(f"[done] {len(selected)} accepted of {args.limit} requested "
          f"({fetched} fetched this pass, {fails} fetch-failures remain); "
          f"scanned {pos + 1}/{len(names)} dataset rows", file=sys.stderr)
    if len(selected) < args.limit:
        print(f"[SHORTFALL] dataset pool exhausted: only {len(selected)} "
              f"pre-2020 candidates exist under the filters "
              f"(already-probed names excluded)", file=sys.stderr)


if __name__ == "__main__":
    main()
