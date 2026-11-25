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
        return 1
    print(f"{result['run_id']}: {result['status'].upper()} - {result['reason']}")
    print(f"rules applied: {result['rules_used']}; "
          f"before {result['before']} -> after {result['after']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
