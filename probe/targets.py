#!/usr/bin/env python3
"""Revival targets list: packages whose FIRST failing error is (a) a removed
unittest.TestCase alias AttributeError, or (b) a PEP-594 module import.

Feeds Kiro's r008 (unittest-aliases shim) and r006 (PEP 594 modules).
Engine-run verdicts in runs/ are authoritative; probe results*.jsonl rows
fill gaps only for packages the engine never ran. Outputs probe/targets.md
with the exact first failing error line per package.

Regenerate: uv run python -I probe/targets.py
"""
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
PROBE = ROOT / "probe"

# The 15 one-to-one aliases from r008's Alias_Table.
ALIASES = frozenset({
    "assertEquals", "assertNotEquals", "assertAlmostEquals",
    "assertNotAlmostEquals", "failUnless", "failIf", "failUnlessEqual",
    "failIfEqual", "failUnlessRaises", "failUnlessAlmostEqual",
    "failIfAlmostEqual", "assert_", "assertRegexpMatches",
    "assertNotRegexpMatches", "assertRaisesRegexp",
})

# PEP 594 dead batteries removed in 3.12/3.13 (r006 covers a subset).
PEP594 = frozenset({
    "aifc", "asynchat", "asyncore", "audioop", "cgi", "cgitb", "chunk",
    "crypt", "formatter", "imghdr", "mailcap", "msilib", "nis", "nntplib",
    "ossaudiodev", "pipes", "smtpd", "sndhdr", "spwd", "sunau", "telnetlib",
    "uu", "xdrlib",
})

def pkg_events():
    """Map pkg -> (first-error text, verdict status) from runs/ events."""
    out = {}
    for d in sorted((ROOT / "runs").glob("2026-*/")):
        ef = d / "events.jsonl"
        if not ef.exists():
            continue
        baseline = {}
        verdict = None
        for ln in ef.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                e = json.loads(ln)
            except Exception:
                continue
            if e.get("type") == "baseline":
                baseline = e
            if e.get("type") == "verdict":
                verdict = e
        pkg = d.name.split("-", 4)[4]
        if pkg and (baseline or verdict):
            text = baseline.get("first_error") or ""
            if verdict and not text:
                text = verdict.get("reason", "")
            out[pkg] = (text, verdict.get("status") if verdict else None)
    return out

ATTR_RE = re.compile("'[^']*' object has no attribute '([A-Za-z_][A-Za-z0-9_]*)'")
NOMOD_RE = re.compile("No module named '([A-Za-z_][A-Za-z0-9_.]*)'")
# verdict statuses that mean the package no longer has a live first failure
FINISHED = {"revived"}


def exact_line(text):
    lines = [l for l in (text or "").splitlines() if l.strip()]
    if not lines:
        return ""
    for l in reversed(lines):
        if ("object has no attribute" in l or "No module named" in l):
            return l.strip()
    return lines[-1].strip()


def probe_rows(skip_lower):
    """Probe results rows for packages the engine never ran."""
    out = {}
    for res in sorted(PROBE.glob("results*.jsonl")):
        for line in res.read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except Exception:
                continue
            pkg = row.get("name")
            if not isinstance(pkg, str) or pkg.lower() in skip_lower:
                continue
            err = row.get("first_error") or ""
            if row.get("category") == "already_works":
                continue
            out.setdefault(pkg, (err, None))
    return out


def classify(text):
    """Return (bucket, matching line) or (None, empty)."""
    for ln in (text or "").splitlines():
        m = ATTR_RE.search(ln)
        if m and m.group(1) in ALIASES:
            return ("alias", ln)
        m = NOMOD_RE.search(ln)
        if m and m.group(1).split(".")[0] in PEP594:
            return ("pep594", ln)
    return (None, "")


def main():
    all_pkgs = pkg_events()
    engine_lower = {k.lower() for k in all_pkgs}
    all_pkgs.update(probe_rows(engine_lower))

    buckets = {"alias": [], "pep594": []}
    rows = {"alias": [], "pep594": []}
    for pkg in sorted(all_pkgs, key=str.lower):
        text, status = all_pkgs[pkg]
        if status in FINISHED:
            continue
        kind, eline = classify(text)
        if kind is None:
            continue
        buckets[kind].append(pkg)
        rows[kind].append("| " + pkg + " | `" + exact_line(eline or text) + "` |")

    out = [
        "# Revival targets (r008 unittest aliases + r006 PEP 594)",
        "",
        "Packages whose FIRST failing error is (a) a removed unittest",
        "alias AttributeError or (b) a PEP 594 module import.",
        "Regenerate: uv run python -I probe/targets.py",
        "",
    ]
    for kind in ("alias", "pep594"):
        out.append("## " + ("(a) removed unittest.TestCase alias AttributeError"
                            if kind == "alias" else
                            "(b) PEP 594 module import"))
        out.append("")
        out.append("| package | exact first failing error |")
        out.append("|---|---|")
        out.extend(rows[kind])
        out.append("")
        out.append("Count: " + str(len(buckets[kind])) + " packages")
        out.append("")
    (PROBE / "targets.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("targets.md written: " + str(len(buckets["alias"])) + " alias, "
          + str(len(buckets["pep594"])) + " pep594")
    return 0


if __name__ == "__main__":
    main()