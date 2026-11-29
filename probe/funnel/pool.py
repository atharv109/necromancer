"""Step 1: build the candidate pool from the ClickHouse public PyPI index.

Source: https://sql-clickhouse.clickhouse.com (user=demo), table pypi.projects
(one row per release file). Used instead of the sethmlarson/pypi-data dump,
which unpacks to >=4.4 GB and did not fit on this disk.

Resumable: each hash bucket is cached under common.CACHE / "pool-raw".
Usage: uv run python probe/funnel/pool.py
"""
import glob
import hashlib
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

from packaging.specifiers import InvalidSpecifier, SpecifierSet

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from common import CACHE  # noqa: E402
from engine.source import github_repo_urls  # noqa: E402

OUT = REPO / "probe" / "funnel" / "pool.jsonl"
RAW = CACHE / "pool-raw"
CH = "https://sql-clickhouse.clickhouse.com/?user=demo"
UA = "necro-funnel"
BUCKETS = 64

# release date of a version = first upload of any of its files; a project's
# latest release = newest final (non pre-release) version, else newest at all.
QUERY = """
WITH latest AS (
  SELECT name, argMax(version, (final, rt)) AS v, argMax(rt, (final, rt)) AS t
  FROM (SELECT name, version, min(upload_time) AS rt,
               NOT match(lower(version), '[0-9.](a|b|c|rc|alpha|beta|pre|preview|dev)[.-]?[0-9]*') AS final
        FROM pypi.projects WHERE cityHash64(name) %% %(n)d = %(b)d
        GROUP BY name, version)
  GROUP BY name
  HAVING t >= toDateTime64('2016-01-01 00:00:00', 3) AND t < toDateTime64('2022-01-01 00:00:00', 3)
)
SELECT p.name AS name, p.version AS version, toString(toDate(any(l.t))) AS release_date,
       anyIf(p.path, p.packagetype = 'sdist') AS sdist_path,
       anyIf(p.size, p.packagetype = 'sdist') AS sdist_size,
       anyIf(p.requires_python, p.packagetype = 'sdist') AS requires_python,
       max(arrayExists(c -> startsWith(c, 'Programming Language :: Python :: 3'), p.classifiers)) AS py3_classifier,
       countIf(p.packagetype = 'bdist_wheel' AND NOT endsWith(p.filename, '-none-any.whl')) AS platform_wheels,
       anyIf(p.project_urls, p.packagetype = 'sdist') AS project_urls,
       anyIf(p.home_page, p.packagetype = 'sdist') AS home_page
FROM pypi.projects AS p INNER JOIN latest AS l ON p.name = l.name AND p.version = l.v
WHERE cityHash64(p.name) %% %(n)d = %(b)d
GROUP BY p.name, p.version
HAVING countIf(p.packagetype = 'sdist') > 0 AND platform_wheels = 0
FORMAT JSONEachRow
"""

def norm(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def fetch_bucket(b):
    dest = RAW / ("bucket_%02d.jsonl" % b)
    if dest.exists():
        return dest.read_text(encoding="utf-8")
    body = (QUERY % {"n": BUCKETS, "b": b}).encode()
    for attempt in range(6):
        try:
            req = urllib.request.Request(CH, data=body, headers={"User-Agent": UA})
            text = urllib.request.urlopen(req, timeout=300).read().decode("utf-8")
            if "DB::Exception" in text[-2000:] and "Code:" in text[-2000:]:
                raise RuntimeError(text[-500:])
            tmp = dest.with_suffix(".tmp")
            tmp.write_text(text, encoding="utf-8")
            tmp.replace(dest)
            return text
        except Exception as exc:
            detail = exc.read()[:500] if hasattr(exc, "read") else exc
            print("bucket", b, "attempt", attempt, detail, flush=True)
            time.sleep(2 ** attempt * 3)
    raise SystemExit("bucket %d failed; rerun to resume" % b)


def admits_py3(spec):
    if not spec:
        return False
    try:
        s = SpecifierSet(spec)
    except InvalidSpecifier:
        return False
    return any(s.contains("3.%d.%d" % (m, p)) for m in range(14) for p in (0, 99))


def repo_url(row):
    """The engine's own rule (engine.source): repo-root github URLs only."""
    proj = dict(e.split(",", 1) for e in row.get("project_urls") or [] if "," in e)
    urls = github_repo_urls({"info": {"project_urls": proj, "home_page": row.get("home_page")}})
    return urls[0] if urls else None


def already_run():
    seen = set()
    for f in glob.glob(str(REPO / "runs" / "*" / "events.jsonl")):
        with open(f, encoding="utf-8-sig") as fh:
            line = fh.readline()
        if line.strip():
            seen.add(norm(json.loads(line)["pkg"]))
    for e in json.loads((REPO / "runs" / "packages.json").read_text(encoding="utf-8-sig")):
        seen.add(norm(e["name"]))
    for f in glob.glob(str(REPO / "probe" / "results*.jsonl")):
        for line in Path(f).read_text(encoding="utf-8-sig").splitlines():
            if line.strip():
                row = json.loads(line)
                name = row.get("name") or row.get("pkg") or row.get("package")
                if name:
                    seen.add(norm(name))
    return seen


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    excluded = already_run()
    rows, stats = {}, {"sdist_pure_in_window": 0, "no_py3": 0, "already_run": 0}
    for b in range(BUCKETS):
        for line in fetch_bucket(b).splitlines():
            r = json.loads(line)
            stats["sdist_pure_in_window"] += 1
            if not (int(r["py3_classifier"]) or admits_py3(r["requires_python"])):
                stats["no_py3"] += 1
                continue
            key = norm(r["name"])
            if key in excluded:
                stats["already_run"] += 1
                continue
            rows[key] = {"name": r["name"], "version": r["version"],
                         "release_date": r["release_date"],
                         "sdist_url": "https://files.pythonhosted.org/packages/" + r["sdist_path"],
                         "sdist_size": int(r["sdist_size"]), "repo_url": repo_url(r)}
        print("bucket %d done, pool=%d" % (b, len(rows)), flush=True)
    # hash order: a fixed, unbiased sample order for step 2
    ordered = sorted(rows, key=lambda k: hashlib.sha256(k.encode()).hexdigest())
    with OUT.open("w", encoding="utf-8", newline="\n") as fh:
        for k in ordered:
            fh.write(json.dumps(rows[k]) + "\n")
    stats.update(excluded_names=len(excluded), pool=len(rows))
    (OUT.parent / "pool-stats.json").write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(stats))


if __name__ == "__main__":
    main()
