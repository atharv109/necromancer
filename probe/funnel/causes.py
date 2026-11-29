"""Classify why every package in the funnel's "Broke on 3.13" population broke.

The classifier is deliberately conservative: applied rules, then all matching
rule matchers, then a small set of explicit text patterns. Conflicting or
insufficient evidence is unclassified.
"""
from __future__ import annotations

import inspect
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(HERE))

from common import read_jsonl  # noqa: E402
from engine.rules import RULES  # noqa: E402
from engine.tiers import BROUGHT_BACK, tier_of_run  # noqa: E402

CAUSES = ("stdlib", "third-party", "toolchain", "test", "unclassified")
RULE_CAUSE = {
    "r001": "stdlib", "r002": "stdlib", "r005": "stdlib",
    "r006": "stdlib", "r009": "stdlib", "r012": "stdlib",
    "r007": "third-party",
    "r003": "toolchain", "r004": "toolchain", "r011": "toolchain",
    "r010": "test", "t001": "test",
}
REMOVED_STDLIB = {
    "aifc", "asynchat", "asyncore", "audioop", "cgi", "cgitb", "chunk",
    "crypt", "distutils", "imghdr", "imp", "lib2to3", "mailcap", "msilib",
    "nis", "nntplib", "ossaudiodev", "pipes", "smtpd", "sndhdr", "spwd",
    "sunau", "telnetlib", "uu", "xdrlib",
}


def latest_results(revive: list[dict], rerun: list[dict]) -> list[dict]:
    """The same combined-view merge as report.latest_results."""
    latest: dict[str, dict] = {}
    order = []
    for source in (revive, rerun):
        for row in source:
            if row["name"] not in latest:
                order.append(row["name"])
                latest[row["name"]] = {}
            latest[row["name"]].update(row)
    return [latest[name] for name in order]


def rule_key(rule_id: str) -> str | None:
    m = re.search(r"(?:MR-2026-)?(r?\d{3}|t\d{3})", rule_id, re.I)
    if not m:
        m = re.search(r"-(\d{3})-", rule_id)
    if not m:
        return None
    key = m.group(1).lower()
    return key if key[0] in "rt" else "r" + key


def cause_for_rules(rule_ids: list[str]) -> tuple[str, str] | None:
    mapped = [(rid, RULE_CAUSE.get(rule_key(rid) or "")) for rid in rule_ids]
    mapped = [(rid, cause) for rid, cause in mapped if cause]
    if not mapped:
        return None
    causes = sorted({cause for _, cause in mapped})
    detail = ", ".join(f"{rid} -> {cause}" for rid, cause in mapped)
    if len(causes) > 1:
        return "unclassified", f"conflicting rules ({detail})"
    return causes[0], detail


def owner_file(error: str, location: str = "") -> str | None:
    text = "\n".join(x for x in (error, location) if x)
    matches = re.findall(r'(?:File\s+)?["\']?([^\n"\']+?\.py)["\']?(?::|, line )\d+', text)
    return matches[-1].strip() if matches else None


def matching_rule_ids(error: str, owner: str | None = None) -> list[str]:
    found = []
    for rule in RULES:
        try:
            params = inspect.signature(rule.matches).parameters.values()
            accepts_owner = sum(p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD,
                                             p.KEYWORD_ONLY) for p in params) >= 2
            if rule.matches(error, owner) if accepts_owner else rule.matches(error):
                found.append(rule.RULE_ID)
        except Exception:
            continue
    return found


def _top(module: str) -> str:
    return module.split(".", 1)[0]


def _own_modules(package: str) -> set[str]:
    normalized = re.sub(r"[-.]+", "_", package).lower()
    return {normalized, normalized.split("_", 1)[0]}


def text_causes(error: str, package: str, install_ok: bool) -> list[tuple[str, str]]:
    """Return every explicit text-pattern claim; the caller resolves conflicts."""
    e = error or ""
    claims: list[tuple[str, str]] = []
    missing = re.search(r"No module named [\"']([^\"']+)[\"']", e, re.I)
    attr = re.search(r"module [\"']([^\"']+)[\"'] has no attribute", e, re.I)
    imported = re.search(r"cannot import name .+? from [\"']([^\"']+)[\"']", e, re.I)
    module = _top((missing or attr or imported).group(1)) if (missing or attr or imported) else None
    if missing and module in REMOVED_STDLIB:
        claims.append(("stdlib", f"removed stdlib module {module}"))
    if (attr or imported) and module in sys.stdlib_module_names:
        claims.append(("stdlib", f"changed stdlib API in {module}"))

    tool_patterns = [
        r"pkg_resources", r"setuptools", r"build_meta", r"InvalidVersion",
        r"invalid version", r"use_2to3", r"No module named ['\"]setuptools['\"]",
        r"error in .+ setup command",
    ]
    if any(re.search(p, e, re.I) for p in tool_patterns):
        claims.append(("toolchain", "setuptools/pip/build-backend pattern"))
    if re.search(r"metadata-generation-failed", e, re.I) and re.search(
            r"setuptools|build_meta|setup\.py|backend", e, re.I):
        claims.append(("toolchain", "metadata generation failed in backend frame"))

    if module and (missing or imported) and module not in sys.stdlib_module_names \
            and module not in REMOVED_STDLIB \
            and module not in _own_modules(package):
        claims.append(("third-party", f"missing third-party module {module}"))
    if not install_ok:
        build = re.search(r"Failed to build\s+([\w.-]+)", e, re.I)
        resolving = re.search(r"No solution found when resolving(?: dependencies)?(?: for)?\s*([\w.-]+)?", e, re.I)
        compiler = re.search(r"(?:gcc|clang|cl\.exe|compiler).*(?:error|failed)|error: command .+ failed", e, re.I | re.S)
        named = build.group(1) if build else (resolving.group(1) if resolving else None)
        if named and re.sub(r"[-_.]+", "-", named).lower() != re.sub(r"[-_.]+", "-", package).lower():
            claims.append(("third-party", f"install failure names dependency {named}"))
        elif compiler and re.search(r"building (?:wheel|extension) for\s+([\w.-]+)", e, re.I):
            dep = re.search(r"building (?:wheel|extension) for\s+([\w.-]+)", e, re.I).group(1)
            if dep.lower() != package.lower():
                claims.append(("third-party", f"compiler failure building dependency {dep}"))

    test_patterns = [
        r"ImportError while loading conftest", r"fixture ['\"].+?['\"] not found",
        r"no exception line \(assertions", r"(?:^|\n)E\s+assert\b", r"AssertionError",
    ]
    test_file = bool(re.search(r"(?:^|[/\\])(?:tests?|test_[^/\\]+)\b.*(?:collection|ImportError|Error)", e, re.I | re.S))
    if install_ok and (test_file or any(re.search(p, e, re.I) for p in test_patterns)):
        claims.append(("test", "pytest/test-code failure pattern"))
    return claims


def classify(package: str, error: str, install_ok: bool = True,
             applied_rules: list[str] | None = None, location: str = "") -> dict:
    applied = applied_rules or []
    decision = cause_for_rules(applied)
    if decision:
        return {"cause": decision[0], "kind": "applied rule", "evidence": decision[1]}
    matched = matching_rule_ids(error, owner_file(error, location))
    decision = cause_for_rules(matched)
    if decision:
        return {"cause": decision[0], "kind": "matcher", "evidence": decision[1]}
    claims = text_causes(error, package, install_ok)
    causes = sorted({cause for cause, _ in claims})
    if len(causes) == 1:
        return {"cause": causes[0], "kind": "text pattern",
                "evidence": "; ".join(detail for _, detail in claims)}
    if len(causes) > 1:
        return {"cause": "unclassified", "kind": "text pattern",
                "evidence": "conflicting patterns: " + "; ".join(f"{c}: {d}" for c, d in claims)}
    return {"cause": "unclassified", "kind": "none", "evidence": "no explicit pattern matched"}


def summarize(records: list[dict]) -> dict:
    result = {}
    for cause in CAUSES:
        rows = [r for r in records if r["cause"] == cause]
        names = sorted((r["name"] for r in rows if r["tier"] in BROUGHT_BACK), key=str.lower)
        result[cause] = {"packages": len(rows), "brought_back": len(names),
                         "rate": len(names) / len(rows) if rows else 0.0,
                         "names_brought_back": names}
    return result


def _events(run_id: str) -> list[dict]:
    return read_jsonl(REPO / "runs" / run_id / "events.jsonl")


def population() -> list[dict]:
    rows = latest_results(read_jsonl(HERE / "revive.jsonl"), read_jsonl(HERE / "rerun.jsonl"))
    return [r for r in rows if r.get("run_id") and r.get("status") != "already_works"]


def collect() -> list[dict]:
    output = []
    for row in population():
        events = _events(row["run_id"])
        baseline = next((e for e in reversed(events) if e.get("type") == "baseline"), {})
        verdict = next((e for e in reversed(events) if e.get("type") == "verdict"), {})
        error = baseline.get("first_error") or row.get("error") or ""
        install_ok = baseline.get("install_ok", row.get("install_ok", True))
        applied = [e["rule_id"] for e in events if e.get("type") == "rule_applied" and e.get("rule_id")]
        applied += [e["rule_id"] for e in events if e.get("type") == "test_dependency" and e.get("rule_id")]
        if verdict.get("modernize_transforms"):
            applied.append("t001-modernize-transforms")
        decision = classify(row["name"], error, install_ok, applied, row.get("location", ""))
        tier = verdict.get("tier") or tier_of_run(events) or row.get("tier") or row.get("status", "")
        output.append({**decision, "name": row["name"], "tier": tier,
                       "first_error": error.splitlines()[0] if error else "(none)",
                       "install_ok": install_ok})
    return output


def _esc(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def render(records: list[dict], summary: dict) -> str:
    lines = ["# Why packages broke on Python 3.13", "", "## Method", "",
             f"Population: **{len(records)}** packages: the latest combined funnel result per package with a run id and status other than `already_works`.", "",
             "Evidence: the last `baseline` event's `first_error` and `install_ok`, falling back to the result row's `error` only when the baseline has no error; plus applied `rule_applied`, r010 `test_dependency`, and t001 test-modernizer evidence.", "",
             "Decision order: applied rules, then every engine rule matcher against the baseline error and owning file, then only the brief's explicit text patterns. The first step with evidence wins; conflicting causes and insufficient evidence are unclassified.", "",
             "## Cause table", "",
             "| cause | packages | brought back | brought-back rate |", "|---|---:|---:|---:|"]
    for cause in CAUSES:
        s = summary[cause]
        lines.append(f"| {cause} | {s['packages']} | {s['brought_back']} | {s['rate']:.1%} |")
    for cause in CAUSES:
        rows = sorted((r for r in records if r["cause"] == cause), key=lambda r: r["name"].lower())
        kinds = Counter(r["kind"] for r in rows)
        lines += ["", f"## {cause}", "", "Evidence kinds: " +
                  ", ".join(f"{k}: {v}" for k, v in sorted(kinds.items())) + ".", "",
                  "Rule/pattern mapping used: " + ("; ".join(sorted({r['evidence'] for r in rows})) if rows else "none") + ".", "",
                  "Brought back: " + (", ".join(summary[cause]["names_brought_back"]) or "none") + ".", "",
                  "| package | tier | deciding evidence | first error line |", "|---|---|---|---|"]
        lines += [f"| {_esc(r['name'])} | {_esc(r['tier'])} | {_esc(r['kind'] + ': ' + r['evidence'])} | {_esc(r['first_error'])} |" for r in rows]
    return "\n".join(lines) + "\n"


def main() -> None:
    records = collect()
    summary = summarize(records)
    (REPO / "probe" / "causes.md").write_text(render(records, summary), encoding="utf-8")
    (REPO / "runs" / "causes.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"Broke on 3.13: {len(records)}")
    for cause in CAUSES:
        s = summary[cause]
        print(f"{cause}: {s['packages']} packages, {s['brought_back']} brought back ({s['rate']:.1%})")


if __name__ == "__main__":
    main()
