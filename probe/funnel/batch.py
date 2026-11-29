"""Mark immutable funnel batch boundaries in the append-only JSONL files."""
import argparse
import datetime
import json
from pathlib import Path

from common import HERE

FILES = ("has-tests.jsonl", "era.jsonl", "revive.jsonl", "has-tests-transient.jsonl")


def line_count(path):
    if not path.exists():
        return 0
    with path.open(encoding="utf-8") as fh:
        return sum(1 for _ in fh)


def mark(number, here=HERE):
    path = here / "batches.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    key = str(number)
    if key in data:
        if number == max(map(int, data)):
            return data[key]  # the newest batch may be resuming after a crash
        raise SystemExit("batch %s is already complete; refusing to overwrite" % number)
    data[key] = {
        "start": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "offsets": {name: line_count(here / name) for name in FILES},
    }
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)
    return data[key]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("mark",))
    parser.add_argument("batch", type=int)
    args = parser.parse_args()
    print(json.dumps(mark(args.batch), sort_keys=True))
