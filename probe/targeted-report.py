#!/usr/bin/env python3
"""Classify the targeted (GitHub-issue-sourced) batch and write probe/targeted.md.

Reads probe/targeted-meta.json (the gh-sourced selection with repo + signals)
and every runs/<id>/events.jsonl whose pkg is in probe/targeted-list.txt.
Classification per verdict:
  revived/partial/blocked/already_works
  failed -> first failing error line, tagged with the first of our rule
  patterns (r001-r008) that targets it, else "no rule match".
"""
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
PROBE = ROOT / "probe"

RULE_PATTERNS = [
    ("r001-imp", re.compile("No module named 'imp'")),
    ("r002-open-U", re.compile("invalid mode: 'U'")),
    ("r003-pep440-version", re.compile("InvalidVersion|Invalid version|metadata-generation-failed|2to3 tool")),
    ("r004-author-2to3", re.compile("use_2to3")),
    ("r005-collections-abc", re.compile("module 'collections' has no attribute")),
    ("r006-pep594", re.compile("No module named '([A-Za-z_][A-Za-z0-9_.]*)'")),
    ("r007-flask-ext", re.compile("No module named 'flask\\.ext'")),
    ("r008-unittest-alias", re.compile("'[^']*' object has no attribute '([A-Za-z_][A-Za-z0-9_]*)'")),
]
PEP594 = {
    "aifc", "asynchat", "asyncore", "audioop", "cgi", "cgitb", "chunk", "crypt",
    "formatter", "imghdr", "mailcap", "msilib", "nis", "nntplib", "ossaudiodev",
    "pipes", "smtpd", "sndhdr", "spwd", "sunau", "telnetlib", "uu", "xdrlib",
}
ALIASES = {
    "assertEquals", "assertNotEquals", "assertAlmostEquals",
    "assertNotAlmostEquals", "failUnless", "failIf", "failUnlessEqual",
    "failIfEqual", "failUnlessRaises", "failUnlessAlmostEqual",
    "failIfAlmostEqual", "assert_", "assertRegexpMatches", "assertNotRegexpMatches",
    "assertRaisesRegexp",
}


def classify_error(text):
    for tag, rx in RULE_PATTERNS:
        for ln in (text or "").splitlines():
            m = rx.search(ln)
            if not m:
                continue
            if tag == "r006-pep594" and m.group(1).split(".")[0] not in PEP594:
                continue
            if tag == "r008-unittest-alias" and m.group(1) not in ALIASES:
                continue
            return tag, ln.strip()
    return None, ""


def load_meta():
    f = PROBE / "targeted-meta.json"
    if not f.exists():
        return {}
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        return {}


def run_records(wanted):
    """{pkg: (status, first-error text)} from tonight's targeted runs."""
    out = {}
    for d in sorted((ROOT / "runs").glob("2026-*/"), reverse=True):
        ef = d / "events.jsonl"
        if not ef.exists():
            continue
        baseline = {}
        verdict = None
        pkg = ""
        for ln in ef.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                e = json.loads(ln)
            except Exception:
                continue
            if e.get("type") == "baseline":
                baseline = e
                pkg = e.get("pkg") or pkg
            if e.get("type") == "verdict":
                verdict = e
        if pkg.lower() not in wanted:
            continue
        text = baseline.get("first_error") or ""
        if verdict and not text:
            text = verdict.get("reason", "")
        out.setdefault(pkg.lower(), (verdict.get("status") if verdict else None, text))
    return out


def main():
    wanted = {x.strip().lower() for x in
              (PROBE / "targeted-list.txt").read_text(encoding="utf-8").splitlines()
              if x.strip()}
    recs = run_records(wanted)
    sel = {r["pypi"]: r for r in load_meta().get("selected", [])}

    lines = [
        "# Targeted runs (GitHub-issue sourcing, r001-r008)",
        "",
        "Found via `gh search issues` over the six error families our rules fix;",
        "kept only repos that are archived or had no commits since 2022 and resolve",
        "to a PyPI package. Engine run with source=auto; 40 packages, 4 at a time.",
        "",
        "| pypi | repo | gh signals | verdict | first failing error (exact) | rule targeting it |",
        "|---|---|---|---|---|---|",
    ]
    revived, rulehit = [], []
    for pkg in sorted(wanted):
        status, text = recs.get(pkg, (None, ""))
        meta = sel.get(pkg) or sel.get(pkg.lower()) or {}
        tag, eline = classify_error(text) if status == "failed" else (None, "")
        verdict_disp = status or "no-run"
        if status in ("revived", "partial"):
            revived.append(pkg)
        if tag:
            rulehit.append((pkg, tag))
        lines.append("| %s | %s | %s | %s | `%s` | %s |" % (
            pkg, meta.get("repo", "-"), ", ".join(meta.get("signals", [])) or "-",
            verdict_disp, (eline or (text or "").strip().splitlines()[-1] if (text or "").strip() else "")[:180],
            tag or ("-")))
    blocks = [
        "",
        "Revived or partial: " + (", ".join(revived) if revived else "none"),
        "",
        "Failed but targeted by one of our rules (r001-r008): " + (", ".join(p + " (" + t + ")" for p, t in rulehit) if rulehit else "none"),
        "",
    ]
    (PROBE / "targeted.md").write_text("\n".join(lines + blocks) + "\n", encoding="utf-8")
    print("revived/partial:", len(revived), "| rule-targetable failures:", len(rulehit), "| rows:", len(lines) - 10)
    return 0


if __name__ == "__main__":
    main()
