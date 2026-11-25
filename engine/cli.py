"""necro CLI: uv run necro revive <pkg>"""

import argparse
import sys

from engine.runner import revive


def main(argv=None):
    ap = argparse.ArgumentParser(prog="necro")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("revive", help="run one revive attempt")
    r.add_argument("pkg")
    args = ap.parse_args(argv)
    try:
        result = revive(args.pkg, log=lambda s: print(s, file=sys.stderr, flush=True))
    except Exception as exc:  # crash loudly, never silently
        print(f"necro: aborted: {exc}", file=sys.stderr, flush=True)
        import glob, json, shutil
        from pathlib import Path
        from engine.runner import RUNS_DIR
        for d in sorted(RUNS_DIR.glob("*")):
            if not d.is_dir():
                continue
            ev = (d / "events.jsonl")
            complete = ev.exists() and any(
                ln.strip() and json.loads(ln).get("type") == "verdict"
                for ln in ev.read_text(encoding="utf-8").splitlines())
            if not complete:
                shutil.rmtree(str(d), ignore_errors=True)
                print(f"necro: removed partial run dir {d} (never reached a verdict)", file=sys.stderr)
        return 1
    print(f"{result['run_id']}: {result['status'].upper()} - {result['reason']}")
    print(f"rules applied: {result['rules_used']}; "
          f"before {result['before']} -> after {result['after']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
