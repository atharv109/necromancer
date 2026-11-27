#!/usr/bin/env bash
# Run step 2 inside a plain Python container: on this host, connections to
# files.pythonhosted.org are reset about half the time; from containers they are
# not. No package code runs. The container sees only a staging copy under
# C:/necro-cache/step2; its jsonl state is the live state (resumable) and is
# copied back into probe/funnel/ on exit.
set -u
cd "$(dirname "$0")/../.."
S=C:/necro-cache/step2
mkdir -p "$S/engine" "$S/probe/funnel"
cp engine/__init__.py engine/source.py engine/sandbox.py "$S/engine/"
cp probe/funnel/common.py probe/funnel/has_tests.py probe/funnel/pool.jsonl "$S/probe/funnel/"
docker rm -f necro-funnel-step2 >/dev/null 2>&1
MSYS_NO_PATHCONV=1 docker run --rm --name necro-funnel-step2 --memory 2g --cpus 2 \
  --user 1000 -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 -v "$S:/work" -w /work \
  python:3.13-slim python -u probe/funnel/has_tests.py "${1:-600}"
rc=$?
cp "$S"/probe/funnel/has-tests*.jsonl probe/funnel/
exit $rc
