"""Revive runner: baseline -> (error -> rule -> tests_run) loop -> verdict.

Loop semantics (per the user's spec): stop when all tests pass (revived), when
the error is inside a test file (blocked), when no rule matches or a rule
brings no progress (failed); keep applying rules while they make progress,
max 8; budget exhausted with improvement still failing -> partial.
"""
from __future__ import annotations

import difflib
import json
import os
import re
import time
from pathlib import Path

import shutil

import engine.sandbox as sandbox
import engine.source as source
from engine import modernize
from engine.events import (
    EventWriter, _EVENT_SCHEMA, make_run_id, update_packages_index)
from engine.guard import GuardViolation, SourceTree, is_test_path, verify_checksums
from engine import tiers
from engine.restore import restored_to_era
from engine.rules import first_matching_rule

FAIL_RE = re.compile(
    r"(ModuleNotFoundError|ImportError|AttributeError|SyntaxError"
    r"|ValueError|InvalidVersion|invalid mode|No module named)")
FRAME_RE = re.compile(r"^(\S+\.py):\d+: in <module>")
UT_FILE_RE = re.compile(r'^File "([^"]+\.py)", line \d+')
SUMM_FRAME_RE = re.compile(r"^(\S+\.py):(\d+): ")
COLLECT_ERR_RE = re.compile(r"ERROR collecting (\S+)")
SUMMARY_RE = re.compile(r"\bin\s+\d+(?:\.\d+)?s\b")
COUNT_RE = re.compile(r"(\d+)\s+(passed|failed|errors?)\b")
NO_TESTS_RE = re.compile(r"no tests ran")
# Captures the quoted module name out of a "No module named '<mod>'" error so
# the r010 test-dependency branch can derive the top-level (first dotted)
# segment it carries in the `test_dependency` event's `module` field.
NO_MODULE_RE = re.compile(r"No module named '([^']+)'")
MISSING_FILE_RE = re.compile(
    r"FileNotFoundError: \[Errno 2\] No such file or directory: '([^']+)'"
)
MAX_RULES = 8
# Sandbox exit codes that mean the test environment never got far enough to run
# the suite: 32 package install failed, 33 no sdist dir, 34 a requested
# test-environment dependency failed to install (the r010 test-install channel),
# 124 the run timed out. Any of these is an "install failure", not a test result.
INSTALL_FAIL_CODES = (32, 33, 34, 124)
RUNS_DIR = Path(__file__).resolve().parents[1] / "runs"
LAST_RUN = {"id": None}


def _missing_file_relpath(out):
    """Return the sdist-relative path named by an install FileNotFoundError."""
    match = MISSING_FILE_RE.search(out or "")
    if not match:
        return None
    path = match.group(1).replace("\\", "/")
    path = re.sub(r"^/work/src/[^/]+/", "", path)
    while path.startswith("./"):
        path = path[2:]
    candidate = Path(path)
    if not path or candidate.is_absolute() or ".." in candidate.parts:
        return None
    return candidate.as_posix()


def work_dir(run_id):
    """Where a run unpacks and tests the package. NECRO_WORK_ROOT moves these
    bulky, disposable trees out of the repo (batch runs: OneDrive sync locks)."""
    root = os.environ.get("NECRO_WORK_ROOT")
    return Path(root) / run_id if root else RUNS_DIR / run_id / "work"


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
    else:
        # unittest discover fallback: "Ran N tests" + OK / FAILED (failures=a, errors=b)
        ran = None
        res = {}
        for line in out.splitlines():
            s = line.strip()
            m = re.match(r"^Ran (\d+) tests?\b", s)
            if m:
                ran, res = int(m.group(1)), {}
                continue
            if ran is None:
                continue
            m = re.search(r"failures=(\d+)", s)
            if m:
                res["failed"] = int(m.group(1))
            m = re.search(r"errors=(\d+)", s)
            if m:
                res["errors"] = int(m.group(1))
            if s == "OK":
                res["failed"] = res.get("failed", 0)
                res["errors"] = 0
        if ran is not None:
            failed = res.get("failed", 0)
            errors = res.get("errors", 0)
            return {"passed": max(ran - failed - errors, 0), "failed": failed,
                    "errors": errors}
    return {"passed": passed, "failed": failed, "errors": errors}


def _missing_module_top_level(error_text):
    """Top-level import name from a "No module named '<mod>'" error, or None.

    Reduces the quoted module to its first dotted segment (so
    `No module named 'dateutil.parser'` yields `dateutil`), matching how r010's
    matcher and table lookup reduce the name. Returns None when the text does
    not carry a quoted missing-module name."""
    m = NO_MODULE_RE.search(error_text or "")
    if m is None:
        return None
    return m.group(1).split(".", 1)[0]


def runner_of(out):
    """Which test runner produced this output (===RUNNER=== marker; default pytest)."""
    marker = None
    for line in (out or "").splitlines():
        if line.startswith("===RUNNER==="):
            marker = line.removeprefix("===RUNNER===").strip()
    return marker if marker in ("pytest", "unittest") else "pytest"


def runner_flags_of(out):
    """Extra pytest flags the sandbox retried with (===PYTEST_FLAGS=== marker)."""
    flags = []
    for line in (out or "").splitlines():
        if line.startswith("===PYTEST_FLAGS==="):
            flags.extend(line.removeprefix("===PYTEST_FLAGS===").split())
    return flags


PYTEST_SUMMARY_HDR_RE = re.compile(r"^=+ short test summary info =+$")
PYTEST_BAD_RE = re.compile(r"^(?:FAILED|FAIL|ERROR) (\S+)")  # pytest < 5.4: FAIL
UT_BAD_RE = re.compile(r"^(?:FAIL|ERROR): (\S+) \(([\w.]+)\)$")


def failing_ids_of(out):
    """Failing/erroring test IDs, in output order, deduplicated.

    pytest: node IDs from the short test summary (`FAILED path::name - msg`).
    unittest: `module.Class.method`; 3.8 prints `name (module.Class)` and 3.11+
    `name (module.Class.name)`, both normalize to the same ID."""
    ids, in_summary = [], False
    for line in (out or "").splitlines():
        s = line.rstrip()
        if PYTEST_SUMMARY_HDR_RE.match(s):
            in_summary = True
            continue
        m = PYTEST_BAD_RE.match(s) if in_summary else None
        if m:
            ids.append(m.group(1))
            continue
        m = UT_BAD_RE.match(s)
        if m:
            name, where = m.groups()
            ids.append(where if where.endswith("." + name) else where + "." + name)
    return list(dict.fromkeys(ids))


def run_meta(out):
    """`runner`, plus `runner_flags` (only when the sandbox retried with flags)
    and `failing_ids` (only when some test failed or errored)."""
    meta = {"runner": runner_of(out)}
    flags = runner_flags_of(out)
    if flags:
        meta["runner_flags"] = flags
    ids = failing_ids_of(out)
    if ids:
        meta["failing_ids"] = ids
    return meta


def write_modernize_diff(run_dir, pristine_tests, tree):
    """Write run_dir/modernize.diff: pristine vs on-disk test files, unified diff.

    After try_modernize the tree holds the accepted modernized tests, or the
    restored pristine bytes on rejection (an empty diff: nothing was kept)."""
    parts = []
    for rel in sorted(pristine_tests):
        old = pristine_tests[rel].splitlines(keepends=True)
        new = tree.read(rel).splitlines(keepends=True)
        parts.extend(difflib.unified_diff(old, new, f"a/{rel}", f"b/{rel}"))
    text = "".join(p if p.endswith("\n") else p + "\n" for p in parts)
    (run_dir / "modernize.diff").write_text(text, encoding="utf-8")


def first_error_of(out):
    skip = ("ImportError while importing test module", "Hint:")
    lines = out.splitlines()
    for line in lines:
        s = line.strip()
        if FAIL_RE.search(s) and not any(s.startswith(p) for p in skip):
            return s[:300]
    # pip hides the real install-failure reason inside a box:
    #   "[1 lines of output]" / "<actual error>" / "[end of output]"
    for i, line in enumerate(lines):
        if re.search(r"lines of output\]", line.strip()):
            for j in range(i + 1, min(i + 10, len(lines))):
                s = lines[j].strip()
                if not s:
                    continue
                if s == "[end of output]":
                    break
                return s[:300]
    return ""


PIP_ERROR_RE = re.compile(r"^ERROR: (?!pip's dependency resolver)")


def reason_error_of(out):
    """The error line a verdict reason shows. first_error_of only knows the
    errors rules match on; fall back to pip's last ERROR line on an install
    failure, then the first pytest short-summary / unittest FAIL line. Empty
    when nothing is recognizable (the caller stores the output tail)."""
    err = first_error_of(out)
    if err:
        return err
    lines = [ln.strip() for ln in (out or "").splitlines()]
    if "===INSTALLFAIL===" in lines:
        pip = [ln for ln in lines if PIP_ERROR_RE.match(ln)]
        if pip:
            return pip[-1][:300]
    in_summary = False
    for s in lines:
        if PYTEST_SUMMARY_HDR_RE.match(s):
            in_summary = True
        elif in_summary and PYTEST_BAD_RE.match(s):
            return s[:300]
        elif UT_BAD_RE.match(s):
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
    # Runtime failures inside a test method carry no import frame: pytest's
    # long-repr puts `<path>.py:<line>: <Error>` AFTER the E-lines (block
    # terminator), the unittest runner puts `File "<path>", line N` before.
    # Scan outward in both directions, nearest-first around the error line
    # (t001's Blocked_By_Test covers runtime test breaks, e.g. an
    # assertEquals AttributeError raised inside a test body).
    for step in range(1, max(len(lines), 1)):
        for pos in (idx - step, idx + step) if idx is not None else (step,):
            if pos < 0 or pos >= len(lines):
                continue
            s = lines[pos].strip()
            m = UT_FILE_RE.match(s)
            if m:
                return m.group(1)
            m = SUMM_FRAME_RE.match(s)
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


def r004_mismatches(tree, expected):
    missing_or_changed = []
    for rel, sha in sorted(expected.items()):
        live = tree.root / rel.replace("\\", "/")
        if not live.exists():
            missing_or_changed.append(rel + " missing")
            continue
        import hashlib as _h
        digest = _h.sha256(live.read_bytes()).hexdigest()
        if digest != sha:
            missing_or_changed.append(rel + " differs")
    return missing_or_changed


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
               "reviving": "reviving", "already_works": "already_works"}
    return mapping.get(verdict_status, "failed")


def _contract_supports_modernize_fields():
    """Whether contract/run-event.schema.json's verdict branch already declares
    `tests_modernized` / `modernize_transforms`.

    This is the Claude-Code-owned additive contract change (task 13). Until it
    lands, the verdict branch's top-level `unevaluatedProperties: false` would
    reject these two fields, so `EventWriter` cannot write them. We detect
    support by inspecting the schema the writer validates against, and only pass
    the new fields into `w.write("verdict", ...)` once the contract defines
    them. The engine side is otherwise fully wired: the modernized verdict
    becomes writable the moment task 13 extends the schema, with no further code
    change here. The ModernizeResult is always carried in the returned value so
    callers see the outcome regardless of the contract state.
    """
    for clause in _EVENT_SCHEMA.get("allOf", []):
        then = clause.get("then", {})
        props = then.get("properties", {})
        if props.get("type", {}).get("const") == "verdict":
            return ("tests_modernized" in props
                    and "modernize_transforms" in props)
    return False


class RunAborted(RuntimeError):
    pass


def _revive_inner(package, log=None, era=None, calls=None):
    def log(msg):
        pass
    log = log or (lambda s: None)
    sandbox.ensure_base_image()
    run_id = make_run_id(package)
    LAST_RUN["id"] = run_id
    work = work_dir(run_id)
    work.mkdir(parents=True, exist_ok=True)
    log(f"[{run_id}] extracting sdist ...")
    cname = "necro-setup-" + re.sub(r"[^a-z0-9-]", "-", package.lower())[:40]
    version = sandbox.extract_sdist(package, work, cname)
    log(f"[{run_id}] version {version}")
    w = EventWriter(run_id, package)
    # Every verdict path writes through w.write. Given an era baseline, tag
    # failed/partial verdicts with restored_to_era (status unchanged), judged on
    # the failing IDs of the latest baseline/tests_run, i.e. the run the
    # verdict's after is from. Every verdict gets its `tier` (engine/tiers.py):
    # a brought-back tier needs >= 1 applied rule or transform, and a 3.13
    # baseline that did not already match the era.
    raw_write, latest = w.write, {"failing_ids": []}
    seen = {"events": [], "baseline": None}

    def write(type, **fields):  # noqa: A002
        if type in ("baseline", "tests_run"):
            ids = fields.get("failing_ids", [])
            # an ID list that misses some failure would skew the subset
            # check: then judge on counts only (no failing_ids key)
            latest.clear()
            if len(ids) == fields["failed"] + fields["errors"]:
                latest["failing_ids"] = ids
            if type == "baseline":
                seen["baseline"] = fields
        elif type == "verdict":
            if era is not None and fields["status"] in ("failed", "partial"):
                fields["restored_to_era"] = restored_to_era(
                    {"after": fields["after"], **latest}, era)
            b = seen["baseline"]
            matches = bool(era is not None and b and b.get("install_ok", True)
                           and tiers.baseline_matches_era(b, era))
            fields["tier"] = tiers.tier(
                fields, tiers.applied_count(seen["events"], fields), matches)
        seen["events"].append({"type": type, **fields})
        return raw_write(type, **fields)
    w.write = write
    pkg_info = None
    try:
        pkg_info = source.pypi_info(package, work=work)
    except Exception as exc:
        log(f"[{run_id}] PyPI metadata fetch failed: {exc}")
    src_url = source.sdist_url(pkg_info) if pkg_info else None
    run_started_fields = {"version": version, "python": "3.13"}
    if src_url:
        run_started_fields["source"] = {"kind": "sdist", "url": src_url, "ref": str(version)}
    first_error2 = None
    w.write("run_started", **run_started_fields)

    src = work / "src"
    sdist_root = next((c for c in src.iterdir() if c.is_dir()), None)
    if sdist_root is None:
        raise RunAborted(f"{run_id}: no sdist root under work/src")
    tree = SourceTree(sdist_root)
    snapshot = tree.checksums()
    ctx = {"pristine_texts": {rel: tree.read(rel) for rel in tree.relpaths(".py")},
           "sdist_root": tree.root, "work": work,
           "cname": "necro-" + re.sub(r"[^a-z0-9-]", "-", package.lower())[:30],
           # Test-environment install channel (r010). A rule whose fix is a
           # test-ONLY dependency appends the mapped PyPI distribution here
           # instead of editing install_requires or any package file; the
           # runner drains it (drain_test_dependencies) into the set of
           # distributions installed into the throwaway test container before
           # the frozen suite is rerun, so the test import resolves without the
           # test file or the package's declared dependencies being touched.
           "test_dependencies": []}
    # Distributions accumulated across the whole run from the ctx channel and
    # passed to every subsequent sandbox.run_tests, so a test-only dependency a
    # rule requested in one iteration stays installed for every later rerun.
    test_env_deps: list[str] = []
    state = {"restarted": False, "git_ref": None, "nogit": None}

    def drain_test_dependencies():
        """Move any rule-requested test-env distributions from ctx into the
        run-wide accumulator, de-duplicated, preserving request order.

        Returns the accumulator so callers can pass it straight to
        ``sandbox.run_tests(..., test_dependencies=...)``. The ctx list is the
        one-way channel a rule writes; this drain is the only reader, so the
        runner -- not any rule -- owns what ultimately reaches the sandbox."""
        for dist in ctx.get("test_dependencies") or []:
            if dist not in test_env_deps:
                test_env_deps.append(dist)
        ctx["test_dependencies"] = []
        return test_env_deps

    def try_git_restart(cname_base, missing_relpath=None):
        """Swap to the GitHub-tagged source (restart): events + state refresh.

        Returns "ok", "notag", "still-notests", or "verified" paths inside."""
        nonlocal tree, snapshot, ctx, b_counts, b_first_error, b_install_ok, b_no_tests
        if state.get("restarted"):
            return "still-notests"

        def _swap_and_rebaseline(source_fields):
            """Shared: write run_started(source), swap /work/src, re-baseline."""
            nonlocal tree, snapshot, ctx, b_counts, b_first_error, b_install_ok, b_no_tests
            w.write("run_started", **source_fields)
            if (work / "src_git").exists():
                shutil.rmtree(work / "src")
                (work / "src_git").rename(work / "src")
            new_root = next((c for c in (work / "src").iterdir() if c.is_dir()), None)
            if new_root is None:
                raise RunAborted(f"{run_id}: no source root after git source swap")
            tree = SourceTree(new_root)
            snapshot = tree.checksums()
            ctx = {"pristine_texts": {rel: tree.read(rel) for rel in tree.relpaths(".py")},
                   "sdist_root": tree.root, "work": work, "cname": cname_base,
                   "test_dependencies": []}
            # The git-tagged source is re-baselined from scratch, but any
            # test-env dependency already requested on the sdist tree stays
            # installed (the import it satisfies exists in the git tree too).
            code2, out2 = sandbox.run_tests(
                work, cname_base + "-git-b", test_dependencies=test_env_deps)
            state["git_out"] = out2
            b_counts = counts_of(out2)
            b_no_tests = (bool(NO_TESTS_RE.search(out2)) or code2 == 5) and not (
                runner_of(out2) == "unittest" and sum(b_counts.values()) > 0)
            b_install_ok = code2 not in INSTALL_FAIL_CODES
            b_first_error = first_error_of(out2)
            w.write("baseline", install_ok=b_install_ok,
                    collected=sum(b_counts.values()), passed=b_counts["passed"],
                    failed=b_counts["failed"], errors=b_counts["errors"],
                    first_error=b_first_error, **run_meta(out2))
            state["restarted"] = True
            state["git_ref"] = str(source_fields["source"]["ref"])
            return "still-notests" if b_no_tests else "ok"

        try:
            gs = source.resolve_git_source(pkg_info or {}, package, work, cname_base + "-git")
        except sandbox.SandboxError as exc:
            if missing_relpath is not None:
                if (work / "src_git").exists():
                    shutil.rmtree(work / "src_git")
                return "notag"
            # verified-commit fallback: ONLY a commit whose non-test files match the
            # sdist byte-for-byte may replace the "no tagged source" verdict.
            before = source.sdist_before_date(pkg_info or {})
            gh_urls = source.github_repo_urls(pkg_info or {})
            sha = None
            vfail = ""
            if before and gh_urls:
                # compare the PRISTINE tree: rules may already have patched
                # /work/src, and a patched setup.py matches no repo commit.
                pr = work / "pristine_src"
                if pr.exists():
                    shutil.rmtree(pr)
                shutil.copytree(work / "src", pr)
                tree_root = Path(ctx["sdist_root"])
                try:
                    for rel, text in ctx["pristine_texts"].items():
                        dest = (pr / tree_root.name / rel).resolve()
                        if not dest.is_relative_to((pr / tree_root.name).resolve()):
                            continue
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        dest.write_text(text, encoding="utf-8", newline="")
                    sha = sandbox.verify_sdist_commit(
                        sandbox.GIT_IMAGE, work, cname_base + "-verify",
                        gh_urls[0], before)
                except sandbox.SandboxError as vexc:
                    sha = None
                    vfail = "verified-source attempt failed: " + str(vexc)[:110]
            if sha:
                return _swap_and_rebaseline({
                    "version": version, "python": "3.13",
                    "source": {"kind": "git", "url": gh_urls[0], "ref": sha,
                               "note": "verified against sdist"}})
            state["nogit"] = (vfail + " | " + str(exc)).strip(" |") if vfail else str(exc)
            return "notag"
        sandbox.clone_tagged_source(sandbox.GIT_IMAGE, work, cname_base + "-clone",
                                    gs["url"], gs["ref"])
        if missing_relpath is not None:
            git_root = next(
                (p for p in (work / "src_git").iterdir() if p.is_dir()), None)
            if git_root is None or not (git_root / missing_relpath).exists():
                if (work / "src_git").exists():
                    shutil.rmtree(work / "src_git")
                return "missing-at-tag"
            note = f"sdist missing {missing_relpath}; present at tag {gs['ref']}"
            log(f"[{run_id}] {note}; restarting from git source")
            return _swap_and_rebaseline({
                "version": version, "python": "3.13",
                "source": {"kind": "git", "url": gs["url"], "ref": gs["ref"],
                           "note": note}})
        return _swap_and_rebaseline({
            "version": version, "python": "3.13",
            "source": {"kind": "git", "url": gs["url"], "ref": gs["ref"]}})


    code, out = sandbox.run_tests(
        work, "necro-test-" + re.sub(r"[^a-z0-9-]", "-", package.lower())[:40] + "-b",
        test_dependencies=drain_test_dependencies())
    (work / "baseline.log").write_text(out, encoding="utf-8", errors="replace")
    b_counts = counts_of(out)
    b_no_tests = (bool(NO_TESTS_RE.search(out)) or code == 5) and not (
        runner_of(out) == "unittest" and sum(b_counts.values()) > 0)
    b_install_ok = code not in INSTALL_FAIL_CODES
    b_first_error = first_error_of(out)
    w.write("baseline", install_ok=b_install_ok,
            collected=sum(b_counts.values()), passed=b_counts["passed"],
            failed=b_counts["failed"], errors=b_counts["errors"],
            first_error=b_first_error, **run_meta(out))
    log(f"[{run_id}] baseline code={code} {b_counts} install_ok={b_install_ok}")
    missing_relpath = _missing_file_relpath(out) if code in INSTALL_FAIL_CODES else None
    if missing_relpath is not None:
        missing_path = (sdist_root / missing_relpath).resolve()
        if (missing_path.is_relative_to(sdist_root.resolve())
                and not missing_path.exists()):
            outcome = try_git_restart(cname, missing_relpath=missing_relpath)
            if outcome == "ok":
                out = state["git_out"]
    if b_no_tests and b_install_ok:
        # The sdist has no tests: try the GitHub repo pinned to the release tag.
        outcome = try_git_restart(cname)
        if outcome == "ok":
            out = state["git_out"]  # the rule loop reads the clone's output
        if outcome in ("notag", "still-notests", None):
            # No runnable test suite anywhere (after the git restart was tried):
            # engage c001 behavior-match (Req 11.2) instead of the bare failed
            # verdict. c001 owns its own EventWriter calls; it applies the
            # EXISTING migration rules via the apply_rules callback below between
            # its Record and Replay stages (Req 5.1, 9, 11.3) -- the runner never
            # lets c001 reimplement the rule loop or edit the tree itself.
            from engine.behavior import run_behavior_match

            def apply_rules():
                """Run the existing migration-rule loop against the tree.

                Drives the source rules by the import error the modernized
                package surfaces in the Replay Python (3.13), applying one
                matching source rule per round (test files are never touched),
                up to the MAX_RULES budget. This is the SAME rule machinery the
                main loop uses; c001 only invokes it, it does not reimplement it.
                """
                applied = 0
                while applied < MAX_RULES:
                    err = sandbox.import_probe_error(
                        work, cname + f"-imp{applied}",
                        ctx.get("behavior_module") or tree.root.name)
                    if not err:
                        break
                    rule = first_matching_rule(err, "")
                    if rule is None:
                        break
                    ctx["first_error"] = err
                    ctx["owner_file"] = ""
                    try:
                        changed = rule.apply(tree, ctx)
                    except Exception:
                        break
                    if not changed:
                        break
                    w.write("rule_applied", rule_id=rule.RULE_ID,
                            title=rule.TITLE, spec_path=rule.SPEC_PATH,
                            files=changed,
                            diff="\n".join(
                                unified_diff(ctx["pristine_texts"].get(rel, ""),
                                             tree.read(rel), rel)
                                for rel in changed) or "(no textual diff)")
                    verify_checksums(tree, snapshot)
                    applied += 1

            if calls is not None:
                ctx["call_script"] = calls  # worker-written (necro revive --calls)
            try:
                bv = run_behavior_match(package, tree, ctx, w, run_id,
                                        pkg_info or {}, apply_rules)
            except (sandbox.SandboxError, GuardViolation) as exc:
                reason = (state.get("nogit", "") if outcome == "notag"
                          else "no tagged source with tests")
                if state.get("restarted") and outcome == "still-notests":
                    reason = f"no tests in source (git {state['git_ref']})"
                reason = f"behavior-match could not run ({exc}); {reason}"
                fe = w.write("verdict", status="failed", reason=reason[:290],
                             before=b_counts, after=b_counts)
                update_packages_index(package, version,
                                      _probe_category(package), "failed", run_id)
                return {"run_id": run_id, "status": "failed",
                        "reason": fe["reason"], "rules_used": 0,
                        "before": b_counts, "after": b_counts}
            update_packages_index(
                package, version, _probe_category(package),
                _classify_packages_status(bv["status"]), run_id)
            result = {"run_id": run_id, "status": bv["status"],
                      "reason": bv["reason"], "rules_used": 0,
                      "before": b_counts, "after": b_counts}
            if bv.get("report_status"):
                result["report_status"] = bv["report_status"]
            return result
    if (b_install_ok and not b_no_tests and b_counts["passed"] > 0
            and b_counts["failed"] == 0 and b_counts["errors"] == 0):
        # Nothing is broken: no first_error exists, so no rule can match and
        # the rule loop would mis-record "no matching rule for remaining
        # error: " on a package that is simply not dead (hit on mock-open).
        # already_works is a contract verdict status (see run-event schema).
        fe = w.write("verdict", status="already_works",
                     reason="all %d original tests pass on Python 3.13 at baseline; package is not dead" % b_counts["passed"],
                     before=b_counts, after=b_counts)
        update_packages_index(package, version, _probe_category(package),
                              "already_works", run_id)
        return {"run_id": run_id, "status": "already_works",
                "reason": fe["reason"], "rules_used": 0,
                "before": b_counts, "after": b_counts}
    baseline = dict(b_counts)
    prev = dict(b_counts)
    first_error = b_first_error
    rules_used = 0
    used_r004 = False
    verdict = None
    while rules_used < MAX_RULES:
        owner = owner_file_of(out, first_error)
        if first_error and owner and is_test_path(owner.replace("\\", "/")):
            # Blocked_By_Test: the first unresolved error lives in a test file,
            # so no source-only rule may touch it. The Test Modernizer tier is
            # the one sanctioned exception. It gets the live SourceTree and the
            # same ctx the rules use (pristine_texts / work / cname); it either
            # accepts a bounded, Verifier-gated modernization or defers back to
            # the existing blocked verdict below, unchanged (Req 1.1-1.3, 9.2).
            log(f"[{run_id}] break inside test file -> try test modernizer")
            # r010 test-dependency branch (Req 11): before the modernizer runs,
            # consult the file-aware registry WITH the test-file owner. r010
            # claims a test-file missing-module error whose top-level is a
            # MODULE_TO_DIST key (e.g. `six`, `yaml`), because that undeclared
            # import is a test-ONLY dependency the author never declared -- not a
            # test defect the modernizer should rewrite. (The distutils entry is
            # deliberately NOT claimed in a test file; see r010.matches.) When
            # r010 claims it, its apply() appends the mapped distribution to
            # ctx["test_dependencies"] and writes no file; we drain that into a
            # TEST-ENVIRONMENT-ONLY rerun and emit a `test_dependency` run event.
            # The test file itself is never edited (the checksum verification
            # below still holds). Only when r010 does NOT claim the test-file
            # error does the modernizer run exactly as before (the else path).
            ctx["first_error"] = first_error
            ctx["owner_file"] = owner
            # r010 test-dependency loop. A single run may be missing SEVERAL
            # undeclared test-only dependencies (e.g. talon needs `pynose` then
            # `mock`): each install surfaces the next missing import at collection
            # time. Keep installing mapped distributions while the first error
            # still lives in a TEST file and r010 claims it, reruning the suite
            # after each install. The loop stops when the suite passes (revived),
            # when r010 no longer claims the error, when no new dependency was
            # requested, or when an install fails. `installed_dists` accumulates
            # the ones installed this branch for the revived reason text.
            installed_dists: list[str] = []
            td_counts = None
            td_install_fail = False
            td_outcome = None  # "revived" | "no-claim" | "no-progress" | "install-fail"
            while True:
                # Only a TEST-file missing-module error is a test-env install.
                # Once the error has moved into package source (fix 3), stop the
                # loop WITHOUT applying a rule here, so r010's SOURCE path runs in
                # the main rule loop (and is recorded as a rule_applied) rather
                # than being silently consumed as a would-be test dependency.
                if not (owner and is_test_path(owner.replace("\\", "/"))):
                    td_outcome = "no-claim"
                    break
                td_rule = first_matching_rule(first_error, owner)
                if (td_rule is None
                        or td_rule.RULE_ID != "MR-2026-010-missing-dependency"):
                    td_outcome = "no-claim"
                    break
                module = _missing_module_top_level(first_error)
                dist = td_rule.MODULE_TO_DIST.get(module) if module else None
                ctx["first_error"] = first_error
                ctx["owner_file"] = owner
                deps_before = len(ctx.get("test_dependencies") or [])
                try:
                    td_rule.apply(tree, ctx)
                except Exception as exc:
                    verdict = w.write(
                        "verdict", status="failed",
                        reason=(f"rule {td_rule.RULE_ID} raised on a test-file "
                                f"import: {exc}")[:290],
                        before=baseline, after=prev)
                    break
                requested = len(ctx.get("test_dependencies") or []) > deps_before
                # Already installed and the import still fails: reinstalling the
                # same distribution cannot help, so stop instead of looping.
                if not (requested and module and dist) or dist in installed_dists:
                    td_outcome = "no-progress"
                    break
                # TEST ENVIRONMENT ONLY: the drained distribution is installed
                # into the throwaway test container; no package file is edited.
                installed_dists.append(dist)
                w.write("test_dependency", module=module, distribution=dist,
                        rule_id=td_rule.RULE_ID, test_file=owner)
                log(f"[{run_id}] r010 test-env dependency {module} -> {dist} "
                    f"(test file {owner}); rerunning suite")
                t0 = time.monotonic()
                code, out = sandbox.run_tests(
                    work,
                    "necro-test-" + re.sub(r"[^a-z0-9-]", "-", package.lower())[:40]
                    + f"-td{len(installed_dists)}",
                    test_dependencies=drain_test_dependencies())
                dur = round(time.monotonic() - t0, 2)
                (work / f"test_dependency{len(installed_dists)}.log").write_text(
                    out, encoding="utf-8", errors="replace")
                td_counts = counts_of(out)
                td_install_fail = code in INSTALL_FAIL_CODES
                w.write("tests_run", collected=sum(td_counts.values()),
                        passed=td_counts["passed"], failed=td_counts["failed"],
                        errors=td_counts["errors"], duration_s=dur,
                        output_tail=output_tail(out), **run_meta(out))
                # The test file must be byte-for-byte unchanged (r010 wrote no
                # file); confirm before any revived verdict, exactly as the main
                # rule loop does after a source edit.
                verify_checksums(tree, snapshot)
                if td_install_fail:
                    td_outcome = "install-fail"
                    break
                td_pass = (td_counts["failed"] == 0 and td_counts["errors"] == 0
                           and td_counts["passed"] > 0)
                if td_pass:
                    td_outcome = "revived"
                    break
                # Suite still failing: recompute the first error. If it is a
                # different test-file missing dependency r010 can map, the loop
                # installs that one next (the talon pynose->mock case).
                first_error = first_error_of(out)
                owner = owner_file_of(out, first_error)
            if verdict is not None:
                # The loop wrote a failed verdict (rule raised); stop the run.
                break
            if td_outcome == "revived":
                log(f"[{run_id}] test-env dependencies satisfied -> revived {td_counts}")
                dists_text = ", ".join(installed_dists)
                verdict = w.write(
                    "verdict", status="revived",
                    reason=(f"all {td_counts['passed']} original tests pass on "
                            f"Python 3.13 after installing the undeclared test-only "
                            f"dependenc{'y' if len(installed_dists) == 1 else 'ies'} "
                            f"{dists_text} into the test environment; no package file "
                            f"or test file was edited (test files checksum-verified "
                            f"unchanged)"),
                    before=baseline, after=td_counts)
                break
            # Fix 3: after the test-dependency install(s), the first unresolved
            # error may have moved OUT of the test files into PACKAGE SOURCE
            # (e.g. street-address: installing a test dep uncovers `six` missing
            # in streetaddress/streetaddress.py). A source-owned error is not a
            # Blocked_By_Test case -- a source rule (r010's install_requires path)
            # can clear it -- so hand control back to the normal rule loop rather
            # than running the modernizer or emitting blocked. `continue` restarts
            # the outer while with the refreshed first_error/owner; the rule-not-
            # firing guards below still apply if nothing matches.
            if (installed_dists and first_error and owner
                    and not is_test_path(owner.replace("\\", "/"))):
                log(f"[{run_id}] test-env dependency install uncovered a "
                    f"package-source error in {owner} -> back to the rule loop")
                continue
            result = modernize.try_modernize(tree, ctx)
            write_modernize_diff(
                RUNS_DIR / run_id,
                {rel: text for rel, text in ctx["pristine_texts"].items()
                 if tree.is_test(rel)},
                tree)
            if result.accepted and result.transforms_applied:
                t0 = time.monotonic()
                code, out = sandbox.run_tests(
                    work, "necro-test-" + re.sub(r"[^a-z0-9-]", "-", package.lower())[:40] + "-mod",
                    test_dependencies=drain_test_dependencies())
                dur = round(time.monotonic() - t0, 2)
                (work / "modernize.log").write_text(out, encoding="utf-8", errors="replace")
                counts = counts_of(out)
                install_fail = code in INSTALL_FAIL_CODES
                w.write("tests_run", collected=sum(counts.values()),
                        passed=counts["passed"], failed=counts["failed"],
                        errors=counts["errors"], duration_s=dur,
                        output_tail=output_tail(out), **run_meta(out))
                modern_pass = (counts["failed"] == 0 and counts["errors"] == 0
                               and counts["passed"] > 0 and not install_fail)
                if modern_pass:
                    log(f"[{run_id}] tests modernized -> revived {counts}")
                    extra = {}
                    if _contract_supports_modernize_fields():
                        extra = {"tests_modernized": True,
                                 "modernize_transforms": result.transforms_applied}
                    verdict = w.write(
                        "verdict", status="revived",
                        reason=("all original tests pass on Python 3.13 after "
                                "the test modernizer applied "
                                + ", ".join(result.transforms_applied)
                                + "; a verifier re-applied the same transforms to "
                                "the pristine tests and got byte-identical files "
                                "with the same test and assertion counts"),
                        before=baseline, after=counts, **extra)
                    verdict = dict(verdict)
                    verdict["tests_modernized"] = True
                    verdict["modernize_transforms"] = list(result.transforms_applied)
                    verdict["report_status"] = "revived (tests modernized)"
                    break
                # Modernization accepted but the suite still fails: fall through
                # to the existing blocked verdict, unchanged (Req 1.3 / design).
                log(f"[{run_id}] modernized but still failing {counts} -> blocked")
            # Rejected by the Verifier, or no transform changed a file, or the
            # modernized suite still fails: the pristine tests are intact and
            # tests_modernized stays false with modernize_transforms empty.
            verdict = w.write("verdict", status="blocked",
                              reason=f"the break is inside a test file ({owner}); migration policy forbids editing tests",
                              before=baseline, after=prev)
            break
        rule = first_matching_rule(first_error, owner)
        if rule is None:
            if b_no_tests and b_install_ok:
                verdict = w.write("verdict", status="failed",
                                  reason="no tests in sdist",
                                  before=baseline, after=prev)
            elif "===TIMEOUT===" in out:
                verdict = w.write("verdict", status="failed",
                                  reason="suite cannot be run with pytest: sandbox run exceeded the 180s timeout with no matching rule for the stall",
                                  before=baseline, after=prev)
            else:
                shown = reason_error_of(out)
                extra = {} if shown else {"error_tail": output_tail(out, 20)}
                verdict = w.write("verdict", status="failed",
                                  reason=(f"no matching rule for remaining error: {shown[:120]}"
                                          if shown else
                                          "no matching rule; no error line found (see error_tail)"),
                                  before=baseline, after=prev, **extra)
            break
        # Carry the current error text and its owning file to the rule through
        # ctx. Rules whose apply() must re-parse the error that matches() saw
        # (e.g. r010 resolving the missing module, and classifying the importing
        # file) read ctx["first_error"]/ctx["owner_file"]; rules that work purely
        # from the source tree ignore them. Refreshed every iteration so the text
        # always reflects the error the selected rule is being asked to clear.
        ctx["first_error"] = first_error
        ctx["owner_file"] = owner
        test_deps_before = len(ctx.get("test_dependencies") or [])
        try:
            pre = {rel: tree.read(rel) for rel in tree.relpaths(".py")}
            changed = rule.apply(tree, ctx)
            if rule.RULE_ID == "MR-2026-004-author-2to3":
                used_r004 = True
        except Exception as exc:
            changed = []
            apply_error = f"rule {rule.RULE_ID} raised: {exc}"
            verdict = w.write("verdict", status="failed", reason=apply_error[:290],
                              before=baseline, after=prev)
            break
        # A rule makes progress either by editing a source file (non-empty
        # `changed`) OR by requesting a test-environment-only dependency through
        # the ctx channel (r010's test-import branch, which writes no file). A
        # test-dep request is real progress: the drained dependency is installed
        # into the test container below, so the rule is NOT "changed nothing".
        requested_test_dep = (
            len(ctx.get("test_dependencies") or []) > test_deps_before)
        if not changed and not requested_test_dep:
            verdict = w.write("verdict", status="failed",
                              reason=f"rule {rule.RULE_ID} matched but changed nothing: {first_error[:100]}",
                              before=baseline, after=prev)
            break

        if changed:
            # Source edit: record the rule_applied event with its file diff. A
            # test-dep-only request edits no file, so it has no files/diff to put
            # in a rule_applied event; recording that install as a run event is
            # the additive-contract work in task 6.2 (not yet landed), so no
            # event is emitted here -- the install itself still happens via the
            # drain below. This is the explicit 6.1/6.2 seam, not a silent skip.
            w.write("rule_applied", rule_id=rule.RULE_ID, title=rule.TITLE,
                    spec_path=rule.SPEC_PATH, files=changed,
                    diff="\n\n".join(unified_diff(pre[rel], tree.read(rel), rel)
                                      for rel in changed))
        else:
            log(f"[{run_id}] {rule.RULE_ID} requested test-env dependency "
                f"(no file change; recording event is task 6.2)")
        rules_used += 1
        log(f"[{run_id}] applied {rule.RULE_ID}")

        # Drain any test-env dependency the rule just requested through the ctx
        # channel into the run-wide set, so this rerun installs it into the test
        # container before the frozen suite runs (r010's test-import branch).
        t0 = time.monotonic()
        code, out = sandbox.run_tests(
            work, "necro-test-" + re.sub(r"[^a-z0-9-]", "-", package.lower())[:40] + f"-i{rules_used}",
            test_dependencies=drain_test_dependencies())
        dur = round(time.monotonic() - t0, 2)
        (work / f"iter{rules_used}.log").write_text(out, encoding="utf-8", errors="replace")
        counts = counts_of(out)
        install_fail = code in INSTALL_FAIL_CODES
        w.write("tests_run", collected=sum(counts.values()), passed=counts["passed"],
                failed=counts["failed"], errors=counts["errors"],
                duration_s=dur, output_tail=output_tail(out), **run_meta(out))
        if used_r004:
            bad = r004_mismatches(tree, ctx.get("r004_expected") or {})
            if bad:
                raise GuardViolation("2to3 shape verification failed: " + ", ".join(bad[:5]))
        else:
            verify_checksums(tree, snapshot)
        pytest_empty = bool(NO_TESTS_RE.search(out)) or code == 5
        unittest_ran = runner_of(out) == "unittest" and sum(counts.values()) > 0
        if (not install_fail) and pytest_empty and not unittest_ran:
            outcome = try_git_restart(cname)
            if outcome == "ok":
                continue  # git restart took over; loop re-baselines from the new tree
            reason = "no tests in sdist"
            if outcome == "still-notests":
                reason = f"no tests in source (git {state['git_ref']})"
            elif outcome == "notag":
                reason = state.get("nogit") or "no tagged source with tests"
            verdict = w.write("verdict", status="failed",
                              reason=reason[:290],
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
                              before=baseline, after=counts, author_2to3=used_r004)
            break

        prev = dict(counts)
    if verdict is None and rules_used >= MAX_RULES:
        verdict = w.write("verdict", status="partial",
                          reason="8-rule budget exhausted; suite improved but still failing",
                          before=baseline, after=prev, author_2to3=used_r004)
    if verdict is None:
        raise RunAborted(f"{run_id}: loop exited without a verdict")
    update_packages_index(package, version, _probe_category(package),
                          _classify_packages_status(verdict["status"]), run_id)
    log(f"[{run_id}] verdict {verdict['status']}; packages.json updated")
    tests_modernized = bool(verdict.get("tests_modernized"))
    result = {"run_id": run_id, "status": verdict["status"],
              "reason": verdict["reason"], "rules_used": rules_used,
              "before": baseline, "after": verdict["after"],
              "tests_modernized": tests_modernized,
              "modernize_transforms": list(verdict.get("modernize_transforms") or [])}
    if tests_modernized:
        # Report string distinct from plain "revived" (Req 10.3); the run-event
        # `status` stays the schema-valid "revived".
        result["report_status"] = "revived (tests modernized)"
    return result


class RunAborted(RuntimeError):
    pass


def revive(package, log=None, era=None, calls=None):
    try:
        return _revive_inner(package, log, era=era, calls=calls)
    except Exception:
        # clean only this process's own partial run dir (parallel runs exist)
        own = RUNS_DIR / (LAST_RUN.get("id") or "")
        try:
            ev = own / "events.jsonl"
            complete = ev.exists() and any(
                ln.strip() and json.loads(ln).get("type") == "verdict"
                for ln in ev.read_text(encoding="utf-8").splitlines())
        except OSError:
            complete = False
        if not own.exists():
            complete = True
        if not complete:
            shutil.rmtree(str(own), ignore_errors=True)
            if log:
                log(f"removed partial run dir {own}")
        raise
