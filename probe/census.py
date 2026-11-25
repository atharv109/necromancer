#!/usr/bin/env python3
"""Group observed first_errors (probe results* + engine runs/) into families.

Usage: uv run python probe/census.py  ->  probe/census.md (family, count, packages)
"""
import json
import pathlib
import re
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parents[1]
PROBE = ROOT / "probe"

PEP594 = {
    "aifc", "asynchat", "asyncore", "audioop", "cgitb", "cgi", "chunk", "crypt",
    "formatter", "imghdr", "mailcap", "msilib", "nis", "nntplib", "ossaudiodev",
    "pipes", "smtpd", "sndhdr", "spwd", "sunau", "telnetlib", "uu", "xdrlib",
    "imp", "distutils",
}

FAMILY_ORDER = [
    "no tests in sdist (needs tagged-source fallback)",
    "removed stdlib module (PEP 594 / deprecated)",
    "removed stdlib behavior (open U mode)",
    "collections ABC relocations",
    "removed API attributes or namespaces",
    "build errors (setup/metadata)",
    "suite cannot run under pytest (stall over 180s)",
    "break inside a test file (migration policy: blocked)",
    "test-expectation drift (no rule possible)",
    "environment problems",
    "other / unclassified",
]

FRE = {
    "removed stdlib module (PEP 594 / deprecated)": r"No module named '([A-Za-z_][A-Za-z0-9_.]*)'",
    "removed stdlib behavior (open U mode)": r"invalid mode: 'U'",
    "collections ABC relocations": r"module 'collections' has no attribute",
    "build errors (setup/metadata)": r"InvalidVersion|Invalid version|metadata-generation-failed|2to3 tool",
    "removed API attributes or namespaces": r"flask\.ext|pkg_resources|has no attribute|getargspec",
    "break inside a test file (migration policy: blocked)": r"Missing parentheses in call to 'print'|except [A-Za-z_.]+, e:",
    "test-expectation drift (no rule possible)": r"'SyntaxError' in stdout",
    "environment problems": r"failed-wheel-build|Rust compiler|is required for|is required$",
}


def classify(text):
    t = (text or "").strip()
    if not t:
        return None
    m = re.search(FRE["removed stdlib module (PEP 594 / deprecated)"], t)
    if m and m.group(1).split(".")[0] in PEP594:
        return "removed stdlib module (PEP 594 / deprecated)"
    if re.search(FRE["removed stdlib behavior (open U mode)"], t):
        return "removed stdlib behavior (open U mode)"
    if re.search(FRE["collections ABC relocations"], t):
        return "collections ABC relocations"
    if re.search(FRE["build errors (setup/metadata)"], t):
        return "build errors (setup/metadata)"
    if "cannot be run with pytest" in t:
        return "suite cannot run under pytest (stall over 180s)"
    if re.search(FRE["break inside a test file (migration policy: blocked)"], t):
        return "break inside a test file (migration policy: blocked)"
    if re.search(FRE["removed API attributes or namespaces"], t):
        return "removed API attributes or namespaces"
    if re.search(FRE["test-expectation drift (no rule possible)"], t):
        return "test-expectation drift (no rule possible)"
    if re.search(FRE["environment problems"], t):
        return "environment problems"
    return None


def pkg_families():
    fams = defaultdict(set)
    for d in sorted((ROOT / "runs").glob("2026-*/")):
        ef = d / "events.jsonl"
        if not ef.exists():
            continue
        events = [json.loads(l) for l in ef.read_text(encoding="utf-8").splitlines() if l.strip()]
        baseline = next((e for e in events if e["type"] == "baseline"), {})
        verdict = next((e for e in events if e["type"] == "verdict"), None)
        pkg = d.name.split("-", 4)[4]
        text = baseline.get("first_error") or (verdict.get("reason", "") if verdict else "")
        fam = None
        if verdict and "break is inside a test file" in verdict.get("reason", ""):
            fam = "break inside a test file (migration policy: blocked)"
        elif verdict and "cannot be run with pytest" in verdict.get("reason", ""):
            fam = "suite cannot run under pytest (stall over 180s)"
        else:
            fam = classify(text) or "test-expectation drift (no rule possible)"
        fams[fam].add(pkg)
    for res in sorted(PROBE.glob("results*.jsonl")):
        for line in res.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            pkg = row.get("name")
            if not isinstance(pkg, str):
                continue
            if any(pkg in pkgs for pkgs in fams.values()):
                continue
            if row.get("category") == "no_tests" and not row.get("first_error"):
                fams["no tests in sdist (needs tagged-source fallback)"].add(pkg)
                continue
            if not row.get("first_error"):
                continue  # engine-run evidence (runs/) is authoritative for these
            if row.get("category") == "already_works":
                fams["already works on 3.13 (informational)"].add(pkg)
                continue
            fam = classify(row.get("first_error"))
            if fam is None:
                fam = "environment problems" if row.get("category") == "env" else "test-expectation drift (no rule possible)"
            fams[fam].add(pkg)
    return fams


def main():
    fams = pkg_families()
    lines = [
        "# Necromancer error census",
        "",
        "Grouped from probe/results*.jsonl and runs/*/events.jsonl (engine-run evidence wins).",
        "Regenerate: uv run python probe/census.py",
        "",
        "| family | count | packages |",
        "|---|---|---|",
    ]
    famnames = [f for f in FAMILY_ORDER]
    famnames += sorted(set(fams) - set(FAMILY_ORDER))
    for fam in famnames:
        pkgs = sorted(fams.get(fam, set()), key=str.lower)
        # Windows case-insensitivity: dedupe names differing only in case
        seen, uniq = set(), []
        for name in pkgs:
            k = name.lower()
            if k not in seen:
                seen.add(k)
                uniq.append(name)
        pkgs = uniq
        if not pkgs:
            continue
        lines.append("| " + fam + " | " + str(len(pkgs)) + " | " + ", ".join(pkgs) + " |")
    total = sum(len(v) for v in fams.values())
    lines.append("")
    lines.append("Total: " + str(total) + " packages.")
    (PROBE / "census.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for fam in famnames:
        pkgs = sorted(fams.get(fam, set()), key=str.lower)
        if pkgs:
            print(len(pkgs), fam, "->", ", ".join(pkgs))


if __name__ == "__main__":
    main()
