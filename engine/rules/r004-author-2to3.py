"""r004-author-2to3: the one sanctioned whole-tree 2to3 pass.

Guardrails (spec .kiro/specs/r004-author-2to3.md), enforced in code:
- applies ONLY if the ORIGINAL setup.py (pristine baseline) passed
  use_2to3=True to setup(); a patched copy cannot smuggle it in.
- runs the stock 2to3 from python:3.12-slim over the whole tree inside the
  container; the engine performs no other edits for this rule.
- verify: ctx["r004_expected"] carries sha256 of every 2to3'd pristine file;
  the runner compares live files against it and aborts on any other change.
"""

import hashlib
import re
import shutil

RULE_ID = "MR-2026-004-author-2to3"
TITLE = "author-sanctioned use_2to3 -> stock 2to3 whole tree"
SPEC_PATH = ".kiro/specs/r004-author-2to3.md"


def matches(error_text):
    return bool(re.search(r"2to3 tool|use_2to3", error_text))


def pristine_has_use_2to3(pristine_texts):
    """Pure guard: does the pristine baseline pass use_2to3=True to setup()?"""
    for rel, text in (pristine_texts or {}).items():
        if rel.rsplit("/", 1)[-1] == "setup.py":
            if re.search(r"use_2to3\s*=\s*True", text):
                return True
    return False


def apply(src_dir, ctx=None):
    import engine.sandbox as sandbox

    pristine = (ctx or {}).get("pristine_texts") or {}
    if not pristine_has_use_2to3(pristine):
        return []  # refuse: not author-sanctioned, even if only a patched copy has it
    base = (ctx or {}).get("sdist_root")
    if base is None or src_dir.root != base:
        return []
    sandbox.run_2to3_over(src_dir.root, ((ctx.get("cname")) or "necro-2to3") + "-r4")
    ctx["r004_expected"] = _expected_checksums(sandbox, src_dir, ctx)
    return _changed_files(src_dir, pristine)


def _expected_checksums(sandbox, src_dir, ctx):
    """2to3 a copy of the pristine tree inside the container; hash every .py."""
    scratch = (ctx or {}).get("work") / "_pristine2to3"
    if scratch.exists():
        shutil.rmtree(str(scratch))
        scratch.mkdir(parents=True)
    for rel, text in (ctx or {}).get("pristine_texts", {}).items():
        rel = rel.replace("\\", "/")
        dest = (scratch / rel).resolve()
        if not dest.is_relative_to(scratch.resolve()):
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8", newline="")
    sandbox.run_2to3_over(scratch, ((ctx.get("cname")) or "necro-2to3") + "-exp")
    expected = {}
    for p in sorted(scratch.rglob("*.py")):
        rel = p.relative_to(scratch).as_posix()
        expected[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return expected


def _changed_files(src_dir, pristine):
    changed = []
    for rel, old in pristine.items():
        now_path = src_dir.root / rel
        if not now_path.exists():
            changed.append(rel + " (deleted)")
            continue
        if now_path.read_text(encoding="utf-8", errors="replace") != old:
            changed.append(rel)
    return changed
