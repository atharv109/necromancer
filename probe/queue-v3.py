#!/usr/bin/env python3
"""Build the resumable tranche-3 batch queue.

Reads probe/candidates-v3.txt, excludes any package that already has a
verdict event in runs/<dir>/events.jsonl (event pkg field, exact match --
no slug guessing), and writes the remainder to probe/v3-list.txt.

Re-run this after any interrupted batch pass; it rebuilds the queue from
what actually completed.

Usage: uv run python -I probe/queue-v3.py
"""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
CAND = ROOT / "probe" / "candidates-v3.txt"
OUT = ROOT / "probe" / "v3-list.txt"

candidates = [l.strip() for l in CAND.read_text(encoding="utf-8").splitlines()
              if l.strip()]

done = set()
for ef in (ROOT / "runs").glob("*/events.jsonl"):
    pkg = ""
    has_verdict = False
    for ln in ef.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            e = json.loads(ln)
        except Exception:
            continue
        if e.get("type") == "verdict" and e.get("pkg"):
            has_verdict = True
            pkg = e["pkg"]
    if has_verdict:
        done.add(pkg)

remaining = [p for p in candidates if p not in done]
OUT.write_text("\n".join(remaining) + ("\n" if remaining else ""),
               encoding="utf-8")
print(f"{len(candidates)} candidates; {len(done & set(candidates))} already "
      f"have verdicts; {len(remaining)} remaining -> {OUT.name}")
