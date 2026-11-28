"""Step 5: funnel report, failure-family targets and behavior candidates, all
generated from the jsonl state. Safe to rerun at any point of the funnel.

  uv run --no-sync python probe/funnel/report.py
"""
import collections
import json
import re

from common import HERE, REPO, read_jsonl
from engine.behavior.compare import results_match
from engine.behavior.model import RecordedResult
from engine.tiers import BROUGHT_BACK, tier_of_run

PROBE = REPO / "probe"
TOP_FAMILIES = 5


def run_events(run_id):
    return read_jsonl(REPO / "runs" / run_id / "events.jsonl")


def run_tier(r, era_row):
    """The audited tier (engine/tiers.py): the verdict's own `tier` when the engine
    wrote one, else computed from the run's events and its era row."""
    events = run_events(r["run_id"])
    verdict = next((e for e in reversed(events) if e["type"] == "verdict"), {})
    return verdict.get("tier") or tier_of_run(events, era_row)


def family(error, install_ok=True):
    """Group key for an error line: same missing module / name / attribute."""
    e = re.sub(r"^\s*E\s+", "", error or "").strip()
    found = None
    for pattern, build in (
        (r"No module named '?([\w.]+)'?", lambda m: "ModuleNotFoundError: " + m[1]),
        (r"cannot import name '?([\w.]+)'? from (?:partially initialized module )?'?([\w.]+)",
         lambda m: "ImportError: cannot import name %s from %s" % (m[1], m[2])),
        (r"module '([\w.]+)' has no attribute '(\w+)'",
         lambda m: "AttributeError: module %s has no attribute %s" % (m[1], m[2])),
        (r"'(\w+)' object has no attribute '(\w+)'",
         lambda m: "AttributeError: object has no attribute " + m[2]),
        (r"type object '(\w+)' has no attribute '(\w+)'",
         lambda m: "AttributeError: type %s has no attribute %s" % (m[1], m[2])),
        (r"SyntaxError: (.+)",
         lambda m: "SyntaxError: " + re.sub(r"\s*\(.*\)$", "", m[1])[:80]),
        (r"No solution found when resolving", lambda m: "dependency resolution: no solution"),
        (r"error: command '([^']+)'", lambda m: "compiler/tool failure: " + m[1].split("/")[-1]),
        (r"^([\w.]*(?:Error|Exception|Warning|Version))\b:?\s*(.*)",
         lambda m: "%s: %s" % (m[1].split(".")[-1],
                               re.sub(r"\d+", "N", re.sub(r"'[^']*'|\"[^\"]*\"", "'…'", m[2]))[:70])),
    ):
        m = re.search(pattern, e)
        if m:
            found = build(m)
            break
    if found is None:
        found = re.sub(r"\d+", "N", e)[:90] if e else "no exception line (assertions or no summary)"
    return found if install_ok else "install failure: " + found


def table(rows, head):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(c).replace("|", "\\|") for c in r) + " |" for r in rows]
    return out


def verdict_key(r):
    if r.get("tier"):
        return r["tier"]
    if r["status"] == "revived" and r.get("tests_modernized"):
        return "revived (tests modernized)"
    if r.get("restored_to_era"):  # engine verdict field (engine/restore.py)
        return "restored to era"
    return r["status"]


def latest_results(revive, rerun):
    """One result per package, with later rerun rows superseding revive rows."""
    latest = {}
    order = []
    for row in list(revive) + list(rerun):
        if row["name"] not in latest:
            order.append(row["name"])
            latest[row["name"]] = {}
        latest[row["name"]].update(row)
    return [latest[name] for name in order]


def batch_views(here, has, era, revive):
    """Return batch-1, batch-2, combined rows from the batch-2 offsets."""
    path = here / "batches.json"
    marks = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    mark = marks.get("2", {})
    offsets = mark.get("offsets", {})
    cuts = {
        "has": offsets.get("has-tests.jsonl", len(has)),
        "era": offsets.get("era.jsonl", len(era)),
        "rev": offsets.get("revive.jsonl", len(revive)),
    }
    return {
        "batch 1": {"has": has[:cuts["has"]], "era": era[:cuts["era"]],
                    "rev": revive[:cuts["rev"]]},
        "batch 2": {"has": has[cuts["has"]:], "era": era[cuts["era"]:],
                    "rev": revive[cuts["rev"]:]},
        "combined": {"has": has, "era": era, "rev": revive},
    }


def add_tiers(rows, era):
    era_by = {r["name"]: r for r in era}
    out = []
    for source_row in rows:
        row = dict(source_row)
        if row.get("run_id"):
            row["tier"] = run_tier(row, era_by.get(row["name"])) or row.get("status")
        out.append(row)
    return out


def funnel_rows(view):
    kinds = collections.Counter(r["has_tests"] for r in view["has"])
    worked = [r for r in view["era"] if r.get("worked")]
    ran = [r for r in view["rev"] if r.get("run_id")]
    verdicts = collections.Counter(verdict_key(r) for r in ran)
    broke = [r for r in ran if r["status"] != "already_works"]
    return [
        ["Checked for test files", len(view["has"])],
        ["Have test files (sdist %d, repo tag %d)" % (kinds["sdist"], kinds["repo"]),
         kinds["sdist"] + kinds["repo"]],
        ["Era baseline recorded", len(view["era"])],
        ["Worked then", len(worked)],
        ["Engine verdict", "%d (%d still to run)" % (len(ran), len(worked) - len(view["rev"]))],
        ["Still all-pass on 3.13 (`already_works`)", verdicts["already_works"]],
        ["Broke on 3.13", len(broke)],
    ]


def failure_families(rows):
    groups = collections.defaultdict(list)
    for r in rows:
        if (r.get("run_id") and r.get("status") in ("blocked", "failed")
                and not r.get("restored_to_era")):
            groups[family(r.get("error"), r.get("install_ok", True))].append(r)
    return sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0]))


def main():
    stats = json.loads((HERE / "pool-stats.json").read_text(encoding="utf-8"))
    has = read_jsonl(HERE / "has-tests.jsonl")
    era = read_jsonl(HERE / "era.jsonl")
    original_rev = read_jsonl(HERE / "revive.jsonl")
    rerun = read_jsonl(HERE / "rerun.jsonl")
    rev = latest_results(original_rev, rerun)
    beh = read_jsonl(HERE / "behavior.jsonl")

    views = batch_views(HERE, has, era, original_rev)
    views["combined"]["rev"] = rev
    # A rerun belongs to its package's original batch and supersedes that
    # package's revive row in both that batch and the combined view.
    b1_names = {r["name"] for r in views["batch 1"]["rev"]}
    b2_names = {r["name"] for r in views["batch 2"]["rev"]}
    views["batch 1"]["rev"] = latest_results(views["batch 1"]["rev"],
                                               [r for r in rerun if r["name"] in b1_names])
    views["batch 2"]["rev"] = latest_results(views["batch 2"]["rev"],
                                               [r for r in rerun if r["name"] in b2_names])
    for view in views.values():
        view["rev"] = add_tiers(view["rev"], view["era"])
    rev = views["combined"]["rev"]
    kinds = collections.Counter(r["has_tests"] for r in has)
    with_tests = kinds["sdist"] + kinds["repo"]
    worked = [r for r in era if r.get("worked")]
    ran = [r for r in rev if r.get("run_id")]
    verdicts = collections.Counter(verdict_key(r) for r in ran)
    broke = [r for r in ran if r["status"] != "already_works"]
    not_run = collections.Counter(r["status"] for r in rev if not r.get("run_id"))
    pending = len(worked) - len(rev)

    def unresolved(step):
        done = {r["name"] for r in read_jsonl(HERE / (step + ".jsonl"))}
        rows = read_jsonl(HERE / (step + "-transient.jsonl"))
        return {r["name"]: r["error"] for r in rows if r["name"] not in done}, len(rows)

    L = ["# Funnel report", "",
         "Generated by `probe/funnel/report.py` from the jsonl state in `probe/funnel/`.", "",
         "## Funnel", "",
         "Combined results use each package's latest result; a row in `rerun.jsonl` "
         "supersedes its `revive.jsonl` row."]
    for label in ("batch 1", "batch 2", "combined"):
        rows = funnel_rows(views[label])
        if label == "combined":
            rows.insert(0, ["Pool (latest release 2016-2021, py3, sdist, no platform wheels, not run before)",
                            stats["pool"]])
        L += ["", "### %s" % label.title(), ""] + table(rows, ["stage", "packages"])
    L += ["", "## Verdicts for packages that broke on 3.13", ""]
    L += table([[k, verdicts[k]] for k in
                ("revived", "revived (tests modernized)", "restored to era",
                 "alive (matches era)", "alive (no rule applied)", "partial",
                 "blocked", "failed")],
               ["verdict", "packages"])
    if not_run:
        L += ["", "Worked then but no engine verdict: " +
              ", ".join("%s %d" % kv for kv in sorted(not_run.items())) +
              " (`version_mismatch`: live PyPI's latest differs from the pool index)."]
    revived = [r for r in ran if r["tier"] in BROUGHT_BACK or r["tier"] == "partial"]
    if revived:
        L += ["", "## Revived and partial", ""]
        L += table([[r["name"], r.get("version", ""), verdict_key(r), ", ".join(r["rules"]) or "-",
                     r["after"]["passed"]] for r in sorted(revived, key=lambda r: r["name"])],
                   ["package", "version", "verdict", "rules", "passing after"])

    L += ["", "## Brought back by tier", ""]
    for label in ("batch 2", "combined"):
        brought = collections.defaultdict(list)
        for r in views[label]["rev"]:
            if r.get("run_id") and r.get("tier") in BROUGHT_BACK:
                brought[r["tier"]].append(r["name"])
        L += ["", "### %s" % label.title(), ""]
        L += table([[tier, len(brought[tier]),
                     ", ".join(sorted(brought[tier], key=str.lower)) or "-"]
                    for tier in BROUGHT_BACK],
                   ["tier", "packages", "names"])

    ordered = failure_families(rev)
    L += ["", "## Blocked and failed, by error family", ""]
    L += table([[f, len(rs), sum(r["status"] == "blocked" for r in rs),
                 sum(r["status"] == "failed" for r in rs)] for f, rs in ordered],
               ["family", "packages", "blocked", "failed"])

    L += ["", "## Every package, by tier", ""]
    tiers = collections.defaultdict(list)
    for r in ran:
        tiers[verdict_key(r)].append(r)
    for r in rev:
        if not r.get("run_id"):
            tiers["no engine verdict: " + r["status"]].append(r)
    order = ["revived", "revived (tests modernized)", "restored to era",
             "alive (matches era)", "alive (no rule applied)", "partial",
             "blocked", "failed", "already_works"]
    for k in order + sorted(set(tiers) - set(order)):
        if tiers.get(k):
            L += ["", "### %s (%d)" % (k, len(tiers[k])), "",
                  ", ".join(("%s %s" % (r["name"], r.get("version", ""))).strip()
                            for r in sorted(tiers[k], key=lambda r: r["name"].lower()))]

    L += ["", "## Era baseline: why packages did not work then", ""]
    why = collections.Counter()
    for r in era:
        if r.get("worked"):
            continue
        if not r.get("install_ok"):
            why["install failed"] += 1
        elif not r.get("collected"):
            why["no tests collected"] += 1
        elif "No module named" in (r.get("first_error") or ""):
            why["below 80%: first error is a missing module (often an undeclared test dependency)"] += 1
        else:
            why["below 80%: other"] += 1
    L += table(why.most_common(), ["reason", "packages"])
    missing = collections.Counter(
        family(r["first_error"]) for r in era
        if not r.get("worked") and r.get("install_ok") and "No module named" in (r.get("first_error") or ""))
    if missing:
        L += ["", "Most common missing modules at the era baseline: " +
              ", ".join("%s (%d)" % (k.split(": ")[1], v) for k, v in missing.most_common(10)) + "."]

    stale = [r["name"] for r in broke if r.get("repo_baseline_unlogged")]
    L += ["", "## Caveats", "",
          "- Pool source is the ClickHouse public PyPI index (`pypi.projects`), not the pypi-data dump "
          "(did not fit on disk). The index lacks some releases.",
          "- Step 2 covers a sample of the pool in a fixed hash order, not the whole pool.",
          "- Neither baseline installs undeclared or extra test dependencies, so 3.8 and 3.13 are comparable.",
          "- Era install attempts, first success wins: release-date cutoff; same without build isolation; "
          "2020-01-01 cutoff for older releases. pytest uses max(release date, 2019-11-01). "
          "Installs by attempt: " + ", ".join(
              "%s %d" % kv for kv in sorted(collections.Counter(
                  ("release date, %s" % r["build"]) if r.get("cutoff") == r["release_date"] else "2020-01-01 floor"
                  for r in era if r.get("install_ok")).items())) + ".",
          "- `restored to era`: the engine status stays `failed`/`partial`, but no test fails on 3.13 that "
          "did not already fail on 3.8 (by test ID where both runs name every failure, else by counts). "
          "These are counted only in that tier, not in the error families below.",
          "- Git-source rows with no saved repo baseline log carry no file:line: %d%s." % (
              len(stale), (" (" + ", ".join(stale) + ")") if stale else "")]

    L += ["", "## Transient fetch and infra failures (never counted as results)", ""]
    for step, label in (("has-tests", "step 2"), ("era", "step 3"),
                        ("behavior", "behavior check"), ("revive", "step 4")):
        open_, events = unresolved(step)
        L.append("- %s: %d transient events; %d packages still without a result%s" % (
            label, events, len(open_), (": " + ", ".join(sorted(open_))) if open_ else ""))
    L += ["", "## Quarantined", ""]
    quarantine = HERE / "quarantine.md"
    entries = [line for line in quarantine.read_text(encoding="utf-8").splitlines()
               if line.startswith("- ")] if quarantine.exists() else []
    L += entries or ["(none)"]
    (PROBE / "funnel-report.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    T = ["# Funnel targets: top failure families (blocked + failed on Python 3.13)", "",
         "Generated by `probe/funnel/report.py`. Replaces the earlier r008/r006 list "
         "(in git history; `probe/targets.py` regenerates it).", ""]
    T += table([[i, f, len(rs)] for i, (f, rs) in enumerate(ordered[:TOP_FAMILIES], 1)],
               ["#", "family", "packages"])
    for i, (f, rs) in enumerate(ordered[:TOP_FAMILIES], 1):
        T += ["", "## %d. %s (%d)" % (i, f, len(rs)), ""]
        T += table([[r["name"], r["status"], r.get("location") or "(no file:line in output)",
                     "`%s`" % (r.get("error") or r.get("reason", ""))[:220].replace("`", "'")]
                    for r in sorted(rs, key=lambda r: r["name"])],
                   ["package", "verdict", "file:line", "error text"])
    if len(ordered) > TOP_FAMILIES:
        T += ["", "%d further families with fewer packages are in the report." % (len(ordered) - TOP_FAMILIES)]
    (PROBE / "targets.md").write_text("\n".join(T) + "\n", encoding="utf-8")

    cands = sorted((r for r in beh if r.get("candidate")), key=lambda r: r["name"].lower())
    none = kinds["none"]
    B = ["# Behavior-match candidates", "",
         "Packages with no test files that install on python:3.8-slim with era dependencies "
         "and whose public top-level modules all import.", "",
         "Checked %d of %d no-test packages; %d are candidates." % (len(beh), none, len(cands)), ""]
    B += table([[r["name"], r["version"], r["release_date"], ", ".join(r["modules"])] for r in cands],
               ["name", "version", "release date", "public modules"])
    (PROBE / "behavior-candidates.md").write_text("\n".join(B) + "\n", encoding="utf-8")

    btiers = behavior_report(cands)

    # runs/tiers.json: audited tier per run, for the dashboard (runs written
    # before the engine stamped verdict.tier)
    audited = {r["run_id"]: r["tier"] for r in ran}
    for r in read_jsonl(HERE / "behavior-revive.jsonl"):
        if r.get("run_id"):
            t = btier(dict(r))
            audited[r["run_id"]] = "failed" if t.startswith("failed") else t
    (REPO / "runs" / "tiers.json").write_text(
        json.dumps(audited, indent=0, sort_keys=True) + "\n", encoding="utf-8")

    print(json.dumps({"pool": stats["pool"], "checked": len(has), "with_tests": with_tests,
                      "behavior_tiers": btiers,
                      "era": len(era), "worked": len(worked), "engine": len(ran),
                      "broke": len(broke), "verdicts": dict(verdicts), "no_verdict": dict(not_run),
                      "behavior": [len(cands), len(beh), none]}))


RAISED_RE = re.compile(r"^[A-Za-z_][\w.]*: ")


def rematch(r):
    """c001 recount under the revised match rule (engine/behavior/compare.py) from
    the run's stored behavior_call events and its 3.8 recording. The replayed
    kind is not stored: a replay of a recorded raise is a raise when it has the
    "<type>: <message>" shape. Returns (kept, matched, returned, first_mismatch)."""
    run = REPO / "runs" / r["run_id"]
    kinds = {x["index"]: x["kind"] for x in read_jsonl(run / "behavior" / "recording.jsonl")
             if "index" in x}
    calls = [e for e in run_events(r["run_id"]) if e["type"] == "behavior_call"]
    matched, returned, first = 0, 0, None
    for e in calls:
        kind = kinds.get(e["index"], "value")
        rkind = "raised" if kind == "raised" and RAISED_RE.match(e["replayed"]) else "value"
        returned += kind == "value"
        if results_match(RecordedResult(kind, e["recorded"]), RecordedResult(rkind, e["replayed"])):
            matched += 1
        elif first is None:
            first = {k: e[k] for k in ("index", "call", "recorded", "replayed")}
    return len(calls), matched, returned, first


def btier(r):
    """Audited behavior-match tier of one behavior-revive.jsonl row: recounted
    with the revised match rule; no applied rule -> alive (behavior-verified)."""
    if r["status"] in ("engine_abort", "engine_timeout", "no_call_script"):
        return r["status"]
    if not r.get("behavior_ran"):
        if r.get("reason", "").startswith("behavior-match could not run"):
            return "failed: behavior-match could not run (sandbox install)"
        return "failed: breaks on 3.13 before behavior-match (install/import)"
    kept, matched, returned, first = rematch(r)
    r.update(kept=kept, matched=matched, first_mismatch=first)
    if matched == kept and kept >= 10 and returned >= 10:
        return "revived (behavior-matched)" if r.get("rules") else "alive (behavior-verified)"
    if first:
        return "failed: behavior mismatch"
    return "failed: too few reproducible calls that return a value"


def behavior_report(cands):
    """probe/behavior-match.md: every behavior candidate's c001 outcome."""
    prep = {r["name"]: r for r in read_jsonl(HERE / "behavior-prep.jsonl")}
    runs = {r["name"]: r for r in read_jsonl(HERE / "behavior-revive.jsonl")}
    calls = HERE / "calls"
    tiers, rows = collections.Counter(), []
    for c in cands:
        n, p, r = c["name"], prep.get(c["name"]), runs.get(c["name"])
        if r:
            t = btier(r)
        elif p is None:
            t = "pending: source not extracted yet"
        elif not p.get("prepped"):
            t = ("not run: PyPI latest is a newer version" if p.get("status") == "version_mismatch"
                 else "not run: engine cannot download the sdist")
        elif (calls / (n + ".skip")).exists():
            t = "skipped by worker: no deterministic pure public API"
        elif (calls / (n + ".py")).exists():
            t = "pending: script written, engine not run yet"
        else:
            t = "pending: no call script yet"
        tiers[t] += 1
        rows.append((n, t, r))

    t_of = {n: t for n, t, r in rows}

    def note(r):
        if r.get("first_mismatch"):
            fm = r["first_mismatch"]
            s = "`%s` -> `%s` vs `%s`" % (fm["call"][:70], fm["recorded"][:60], fm["replayed"][:60])
        elif t_of.get(r.get("name")) in ("revived (behavior-matched)", "alive (behavior-verified)"):
            s = ""
        else:
            s = r.get("reason", "")[:150]
        return s.replace("|", "\\|").replace("\n", " ")

    B = ["# Behavior-match (c001) results", "",
         "Packages with no runnable tests: a worker (Claude Haiku) read each candidate's source "
         "and wrote 20-50 bare public-API calls with literal inputs and no expected values "
         "(validated statically). The engine recorded them twice on Python 3.8 with "
         "release-date dependencies, dropped calls whose two recordings differed, applied its "
         "rules, and replayed the kept calls on 3.13. A call matches when its results are equal "
         "after normalizing install paths and NumPy 2 scalar reprs, or both raised the same "
         "exception type (engine/behavior/compare.py, revised 2026-11-28; counts recomputed "
         "from each run's stored calls). Every kept call matching, with >= 10 kept calls that "
         "returned a value, is `revived (behavior-matched)` when at least one rule was applied "
         "and `alive (behavior-verified)` when none was (engine/tiers.py).", "",
         "Generated by `probe/funnel/report.py` from behavior.jsonl, behavior-prep.jsonl, "
         "calls/ and behavior-revive.jsonl.", ""]
    B += table([[t, k] for t, k in tiers.most_common()], ["tier", "packages"])
    B += [""]
    ran = sorted(((n, t, r) for n, t, r in rows if r), key=lambda x: (x[1], x[0].lower()))
    B += ["## Engine runs", ""]
    B += table([[n, t,
                 "%s/%s" % (r.get("matched"), r.get("kept")) if r.get("behavior_ran") else "-",
                 r.get("dropped") if r.get("behavior_ran") else "-", note(r), r.get("run_id", "")]
                for n, t, r in ran],
               ["package", "tier", "matched/kept", "dropped", "first mismatch or reason", "run"])
    (PROBE / "behavior-match.md").write_text("\n".join(B) + "\n", encoding="utf-8")
    return dict(tiers)


if __name__ == "__main__":
    main()
