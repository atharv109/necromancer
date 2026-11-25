"""r002-open-u-mode: open(..., 'U'/'rU') -> open(..., 'r').

Scope: single 'U' or 'rU' mode literal inside an open( call, one call per
line; also codecc.open. Spec: .kiro/specs/r002-open-u-mode.md
"""
RULE_ID = "MR-2026-002-open-u-mode"
TITLE = "open(U) / open(rU) -> open(r)"
SPEC_PATH = ".kiro/specs/r002-open-u-mode.md"


BS = chr(92)
_U_RE = "([\'\"])U" + BS + "1"
_RU_RE = "([\'\"])rU" + BS + "1"


def matches(error_text):
    import re
    return bool(re.search(r"invalid mode[: ]+['\"]?U['\"]?|invalid mode[: ]+['\"]?rU", error_text))


def apply(src_dir, ctx=None):
    import re
    changed = []
    for rel in src_dir.relpaths(".py"):
        if src_dir.is_test(rel):
            continue
        lines = src_dir.read(rel).splitlines(keepends=True)
        out = []
        changed_any = False
        for ln in lines:
            if "open(" in ln or "codecs.open(" in ln or "io.open(" in ln:
                new = re.sub(_U_RE, r"\1r\1", ln)
                new = re.sub(_RU_RE, r"\1r\1", new)
                if new != ln:
                    ln = new
                    changed_any = True
            out.append(ln)
        if changed_any:
            src_dir.write(rel, "".join(out))
            changed.append(rel)
    return changed
