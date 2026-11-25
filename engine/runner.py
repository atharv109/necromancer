"""Revive runner: baseline -> (error -> rule -> tests_run) loop -> verdict.

Loop semantics (per the user's spec): stop when all tests pass (revived), when
the error is inside a test file (blocked), when no rule matches or a rule
brings no progress (failed); keep applying rules while they make progress,
max 8; budget exhausted with improvement still failing -> partial.
"""
from __future__ import annotations

import difflib
import json
import re
import time
from pathlib import Path

import engine.sandbox as sandbox
from engine.events import EventWriter, make_run_id, update_packages_index
from engine.guard import GuardViolation, SourceTree, is_test_path, verify_checksums
from engine.rules import first_matching_rule

FAIL_RE = re.compile(
    r"(ModuleNotFoundError|ImportError|AttributeError|SyntaxError"
    r"|ValueError|InvalidVersion|invalid mode|No module named)")
FRAME_RE = re.compile(r"^(\S+\.py):\d+: in <module>")
COLLECT_ERR_RE = re.compile(r"ERROR collecting (\S+)")
SUMMARY_RE = re.compile(r"\bin\s+\d+(?:\.\d+)?s\b")
COUNT_RE = re.compile(r"(\d+)\s+(passed|failed|errors?)\b")
NO_TESTS_RE = re.compile(r"no tests ran")
MAX_RULES = 8
RUNS_DIR = Path(__file__).resolve().parents[1] / "runs"


def counts_of(out):
    passed = failed = errors = 0
    last = None
    for line in out.splitlines():
        if SUMMARY_RE.search(line) and COUNT_RE.search(line):
            last = line
    if last:
        for m in COUNT_RE.finditer(last):
            v, k = int(m.group(1)), m.group(2).lower()
            if k == "passed":
                passed = v
            elif k == "failed":
                failed = v
            else:
                errors = v
    return {"passed": passed, "failed": failed, "errors": errors}


def first_error_of(out):
    skip = ("ImportError while importing test module", "Hint:")
    for line in out.splitlines():
        s = line.strip()
        if FAIL_RE.search(s) and not any(s.startswith(p) for p in skip):
            return s[:300]
    return ""


def owner_file_of(out, first_error):
    lines = out.splitlines()
    idx = None
    for i, line in enumerate(lines):
        if first_error and line.strip().startswith(first_error[:60]):
            idx = i
            break
    if idx:
        for i in range(idx - 1, -1, -1):
            m = FRAME_RE.match(lines[i])
            if m:
                return m.group(1)
    cm = COLLECT_ERR_RE.search(out)
    return cm.group(1) if cm else ""


def output_tail(out, n=40):
    lines = [ln.rstrip() for ln in out.splitlines() if ln.strip()]
    return lines[-n:]


def error_kind_of(out, text):
    haystack = out or text
    if re.search(r"INSTALLFAIL|InvalidVersion|Invalid version|metadata-generation-failed", haystack):
        return "build"
    if re.search(r"error during collection|ImportError|ModuleNotFoundError", haystack):
        return "import"
    return "test"


def unified_diff(old, new, rel):
    d = difflib.unified_diff(old.splitlines(), new.splitlines(),
                             fromfile="a/" + rel, tofile="b/" + rel,
                             lineterm="")
    return "\n".join(d)


def _probe_category(package):
    path = Path(__file__).resolve().parents[1] / "probe" / "results.jsonl"
    if path.exists():
        for ln in path.read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            row = json.loads(ln)
            if (row.get("name") or "").lower() == package.lower():
                return row.get("category", "env")
    return "env"


def _classify_packages_status(verdict_status):
    mapping = {"revived": "revived", "failed": "failed",
               "blocked": "blocked", "partial": "reviving",
               "reviving": "reviving"}
    return mapping.get(verdict_status, "failed")


class RunAborted(RuntimeError):
    pass


def revive(package, log=None):
    def log(msg):
        pass
    log = log or (lambda s: None)
    sandbox.ensure_base_image()
    run_id = make_run_id(package)
    work = RUNS_DIR / run_id / "work"
    work.mkdir(parents=True, exist_ok=True)
    log(f"[{run_id}] extracting sdist ...")
    cname = "necro-setup-" + re.sub(r"[^a-z0-9-]", "-", package.lower())[:40]
    version = sandbox.extract_sdist(package, work, cname)
    log(f"[{run_id}] version {version}")
    w = EventWriter(run_id, package)
    w.write("run_started", version=version, python="3.13")

    src = work / "src"
    sdist_root = next((c for c in src.iterdir() if c.is_dir()), None)
    if sdist_root is None:
        raise RunAborted(f"{run_id}: no sdist root under work/src")
    tree = SourceTree(sdist_root)
    snapshot = tree.checksums()
    log(f"[{run_id}] {len(snapshot)} test-file checksums taken")

    code, out = sandbox.run_tests(
        work, "necro-test-" + re.sub(r"[^a-z0-9-]", "-", package.lower())[:40] + "-b")
    (work / "baseline.log").write_text(out, encoding="utf-8", errors="replace")
    b_counts = counts_of(out)
    b_no_tests = bool(NO_TESTS_RE.search(out)) or code == 5
    b_install_ok = code not in (32, 33, 124)
    b_first_error = first_error_of(out)
    w.write("baseline", install_ok=b_install_ok,
            collected=sum(b_counts.values()), passed=b_counts["passed"],
            failed=b_counts["failed"], errors=b_counts["errors"],
            first_error=b_first_error)
    log(f"[{run_id}] baseline code={code} {b_counts} install_ok={b_install_ok}")

    baseline = dict(b_counts)
    prev = dict(b_counts)
    first_error = b_first_error
    rules_used = 0
    verdict = None
    while rules_used < MAX_RULES:
        owner = owner_file_of(out, first_error)
        if first_error and owner and is_test_path(owner.replace("\\", "/")):
            log(f"[{run_id}] break inside test file -> blocked")
            verdict = w.write("verdict", status="blocked",
                              reason=f"the break is inside a test file ({owner}); migration policy forbids editing tests",
                              before=baseline, after=prev)
            break
        rule = first_matching_rule(first_error)
        if rule is None:
            if b_no_tests and b_install_ok:
                verdict = w.write("verdict", status="failed",
                                  reason="no tests in sdist",
                                  before=baseline, after=prev)
            else:
                verdict = w.write("verdict", status="failed",
                                  reason=f"no matching rule for remaining error: {first_error[:120]}",
                                  before=baseline, after=prev)
            break
        try:
            pre = {rel: tree.read(rel) for rel in tree.relpaths(".py")}
            changed = rule.apply(tree)
        except Exception as exc:
            changed = []
            apply_error = f"rule {rule.RULE_ID} raised: {exc}"
            verdict = w.write("verdict", status="failed", reason=apply_error[:290],
                              before=baseline, after=prev)
            break
        if not changed:
            verdict = w.write("verdict", status="failed",
                              reason=f"rule {rule.RULE_ID} matched but changed nothing: {first_error[:100]}",
                              before=baseline, after=prev)
            break

        w.write("rule_applied", rule_id=rule.RULE_ID, title=rule.TITLE,
                spec_path=rule.SPEC_PATH, files=changed,
                diff="\n\n".join(unified_diff(pre[rel], tree.read(rel), rel)
                                  for rel in changed))
        rules_used += 1
        log(f"[{run_id}] applied {rule.RULE_ID}")

        t0 = time.monotonic()
        code, out = sandbox.run_tests(
            work, "necro-test-" + re.sub(r"[^a-z0-9-]", "-", package.lower())[:40] + f"-i{rules_used}")
        dur = round(time.monotonic() - t0, 2)
        (work / f"iter{rules_used}.log").write_text(out, encoding="utf-8", errors="replace")
        counts = counts_of(out)
        install_fail = code in (32, 33, 124)
        w.write("tests_run", collected=sum(counts.values()), passed=counts["passed"],
                failed=counts["failed"], errors=counts["errors"],
                duration_s=dur, output_tail=output_tail(out))
        verify_checksums(tree, snapshot)
        if (not install_fail) and (bool(NO_TESTS_RE.search(out)) or code == 5):
            verdict = w.write("verdict", status="failed",
                              reason="no tests in sdist",
                              before=baseline, after=counts)
            break
        log(f"[{run_id}] tests code={code} {counts}")

        if install_fail:
            first_error = first_error_of((work / f"iter{rules_used}.log").read_text(encoding="utf-8", errors="replace"))
        else:
            first_error = first_error_of(out)

        if counts["failed"] == 0 and counts["errors"] == 0 and counts["passed"] > 0 and not install_fail:
            verdict = w.write("verdict", status="revived",
                              reason=f"all {counts['passed']} original tests pass on Python 3.13 (test files checksum-verified unchanged)",
                              before=baseline, after=counts)
            break

        improved = (counts["passed"] > prev["passed"]
                    or (counts["passed"] == prev["passed"]
                        and (counts["failed"] < prev["failed"] or counts["errors"] < prev["errors"])))
        if install_fail:
            improved = True  # a build error moving to a different error is progress on the build chain
        if not improved:
            verdict = w.write("verdict", status="failed",
                              reason=f"no progress after {rule.RULE_ID}: {first_error[:120]}",
                              before=baseline, after=counts)
            break
        prev = dict(counts)
    if verdict is None and rules_used >= MAX_RULES:
        verdict = w.write("verdict", status="partial",
                          reason="8-rule budget exhausted; suite improved but still failing",
                          before=baseline, after=prev)
    if verdict is None:
        raise RunAborted(f"{run_id}: loop exited without a verdict")
    update_packages_index(package, version, _probe_category(package),
                          _classify_packages_status(verdict["status"]), run_id)
    log(f"[{run_id}] verdict {verdict['status']}; packages.json updated")
    return {"run_id": run_id, "status": verdict["status"],
            "reason": verdict["reason"], "rules_used": rules_used,
            "before": baseline, "after": verdict["after"]}


class RunAborted(RuntimeError):
    pass
