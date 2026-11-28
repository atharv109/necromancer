"""necro CLI: uv run necro revive <pkg>"""

import argparse
import json
import sys

from engine.runner import revive


def main(argv=None):
    ap = argparse.ArgumentParser(prog="necro")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("revive", help="run one revive attempt")
    r.add_argument("pkg")
    r.add_argument("--era", type=json.loads, default=None,
                   help="JSON era baseline {collected, passed, failed, errors, failing_ids?}:"
                        " tags failed/partial verdicts with restored_to_era")
    r.add_argument("--calls", type=argparse.FileType("r", encoding="utf-8"),
                   help="behavior-match Call_Script for a package with no tests")
    args = ap.parse_args(argv)
    try:
        calls = args.calls.read() if args.calls else None
        result = revive(args.pkg, log=lambda s: print(s, file=sys.stderr, flush=True),
                        era=args.era, calls=calls)
    except Exception as exc:  # crash loudly, never silently
        print(f"necro: aborted: {exc}", file=sys.stderr, flush=True)
        return 1
    print(f"{result['run_id']}: {result['status'].upper()} - {result['reason']}")
    print(f"rules applied: {result['rules_used']}; "
          f"before {result['before']} -> after {result['after']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
