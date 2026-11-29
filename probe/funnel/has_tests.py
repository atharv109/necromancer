"""Step 2: cheap test filter. Lists archive members only; runs no package code.

sdists are read in memory and repo tag tarballs are streamed, so nothing is
written to disk. State: has-tests.jsonl (final results; skipped on restart) and
has-tests-transient.jsonl (network failures; retried on the next start).
Usage: uv run python probe/funnel/has_tests.py [target]
"""
import io
import os
import sys
import tarfile
import zipfile
from collections import Counter
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

from common import HERE, Transient, append_jsonl, fetch_bytes, open_url, read_jsonl
from engine.source import candidate_refs

OUT = HERE / "has-tests.jsonl"
TRANSIENT = HERE / "has-tests-transient.jsonl"
MAX_SDIST = 25 * 1024 ** 2
MAX_REPO_STREAM = 80 * 1024 ** 2
WORKERS = 6
TRANSIENT_RETRY_CAP = 3
POOL_OFFSET = int(os.environ.get("NECRO_POOL_OFFSET", "0"))


def eligible_rows(pool, done, transient, offset=POOL_OFFSET):
    """Unfinished partition rows plus pre-partition rows explicitly being retried."""
    seen = {r["name"] for r in done}
    transient_counts = Counter(r["name"] for r in transient)
    retry = {name for name, count in transient_counts.items()
             if count < TRANSIENT_RETRY_CAP}
    capped = {name for name, count in transient_counts.items()
              if count >= TRANSIENT_RETRY_CAP}
    return (row for index, row in enumerate(pool)
            if row["name"] not in seen and row["name"] not in capped
            and (index >= offset or row["name"] in retry))


def test_member(path):
    """The member path if it marks a test suite, else None. The first component
    is the archive's top folder and is ignored."""
    parts = path.replace("\\", "/").split("/")[1:]
    if not parts or not parts[-1].endswith(".py"):
        return None
    fn = parts[-1]
    if (any(p in ("tests", "test") for p in parts[:-1])
            or fn.startswith("test_") or fn.endswith("_test.py") or fn == "tests.py"):
        return "/".join(parts)
    return None


def sdist_names(url, blob):
    if url.endswith(".zip"):
        return zipfile.ZipFile(io.BytesIO(blob)).namelist()
    with tarfile.open(fileobj=io.BytesIO(blob)) as tf:
        return tf.getnames()


class _Capped:
    def __init__(self, resp):
        self.resp, self.n = resp, 0

    def read(self, size=-1):
        chunk = self.resp.read(size)
        self.n += len(chunk)
        if self.n > MAX_REPO_STREAM:
            raise OverflowError("repo tarball over %d MB" % (MAX_REPO_STREAM >> 20))
        return chunk


def check_repo(row):
    """(has_tests, reason, ref) for the release tag of the project's repo."""
    base = row["repo_url"].removesuffix(".git").replace(
        "https://github.com/", "https://codeload.github.com/")
    for ref in candidate_refs(row["version"], row["name"]):
        url = "%s/tar.gz/refs/tags/%s" % (base, ref)
        for attempt in range(3):
            resp = open_url(url)
            if resp is None:
                break  # no such tag: try the next candidate
            try:
                with resp, tarfile.open(fileobj=_Capped(resp), mode="r|gz") as tf:
                    for member in tf:
                        hit = member.isfile() and test_member(member.name)
                        if hit:
                            return "repo", hit, ref
                return "none", "no test files in sdist or in repo tag " + ref, ref
            except OverflowError as exc:
                return "none", "no test files in sdist; " + str(exc), ref
            except Exception as exc:
                if attempt == 2:
                    raise Transient("repo stream: " + repr(exc)[:200])
    return "none", "no test files in sdist; no release tag in repo", None


def check(row):
    base = {"name": row["name"], "version": row["version"]}
    if row["sdist_size"] > MAX_SDIST:
        return dict(base, has_tests="skipped", reason="sdist over 25 MB")
    blob = fetch_bytes(row["sdist_url"])
    if blob is None:
        return dict(base, has_tests="skipped", reason="sdist gone (404)")
    try:
        names = sdist_names(row["sdist_url"], blob)
    except Exception as exc:
        return dict(base, has_tests="skipped", reason="unreadable sdist: " + repr(exc)[:150])
    for n in names:
        hit = test_member(n)
        if hit:
            return dict(base, has_tests="sdist", reason=hit)
    if not row.get("repo_url"):
        return dict(base, has_tests="none", reason="no test files in sdist; no github repo")
    kind, reason, ref = check_repo(row)
    return dict(base, has_tests=kind, reason=reason, ref=ref)


def main(target=600):
    pool = read_jsonl(HERE / "pool.jsonl")
    done = read_jsonl(OUT)
    transient_rows = read_jsonl(TRANSIENT)
    transient_counts = Counter(r["name"] for r in transient_rows)
    capped = {name for name, count in transient_counts.items()
              if count >= TRANSIENT_RETRY_CAP}
    done_names = {r["name"] for r in done}
    skipped = len({row["name"] for row in pool
                   if row["name"] not in done_names and row["name"] in capped})
    print("transient retry cap: skipped=%d" % skipped, flush=True)
    passed = sum(r["has_tests"] in ("sdist", "repo") for r in done)
    todo = eligible_rows(pool, done, transient_rows)
    running, checked, transient = {}, len(done), 0
    with ThreadPoolExecutor(WORKERS) as ex:
        while True:
            # never submit more than could still be needed to reach the target
            while len(running) < min(WORKERS, target - passed):
                row = next(todo, None)
                if row is None:
                    break
                running[ex.submit(check, row)] = row
            if not running:
                break
            finished, _ = wait(running, return_when=FIRST_COMPLETED)
            for fut in finished:
                row = running.pop(fut)
                try:
                    res = fut.result()
                except Exception as exc:
                    transient += 1
                    append_jsonl(TRANSIENT, {"name": row["name"], "version": row["version"],
                                             "error": str(exc)[:250]})
                    continue
                append_jsonl(OUT, res)
                checked += 1
                passed += res["has_tests"] in ("sdist", "repo")
                if checked % 100 == 0:
                    print("checked=%d passed=%d transient=%d" % (checked, passed, transient), flush=True)
    print("DONE checked=%d passed=%d transient=%d" % (checked, passed, transient), flush=True)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 600)
