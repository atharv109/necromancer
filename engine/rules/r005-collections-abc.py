"""r005-collections-abc: collections.<ABC> -> collections.abc.<ABC>.

Scope (PEP 594 removals in Python 3.10): attribute uses like
collections.MutableMapping, and `from collections import <moved names>` when
EVERY named import was moved. Never touches collections.abc.* and never
touches tests.

Spec: .kiro/specs/r005-collections-abc.md
"""

import re

RULE_ID = "MR-2026-005-collections-abc"
TITLE = "ABCs moved off collections -> collections.abc"
SPEC_PATH = ".kiro/specs/r005-collections-abc.md"

_MOVED = ("Hashable", "Sized", "Callable", "Iterable", "Iterator",
          "Reversible", "Container", "ByteString", "Mapping",
          "MutableMapping", "MutableSequence", "MutableSet", "Sequence",
          "Set", "MappingView", "KeysView", "ItemsView", "ValuesView")
_NAMES = "|".join(_MOVED)


def matches(error_text):
    return bool(re.search(
        r"module 'collections' has no attribute '(\w+)'"
        r"|cannot import name '\w+' from 'collections'", error_text))


def apply(src_dir, ctx=None):
    changed = []
    attr_re = re.compile(r"(?<!abc\.)\bcollections\.(" + _NAMES + r")\b")

    def fix_import_line(m):
        names = [n.strip() for n in m.group(1).split(",")]
        if names and all(n in _MOVED for n in names):
            return "from collections.abc import " + ", ".join(names)
        return m.group(0)

    import_re = re.compile(r"^from collections import ([A-Za-z_, ]+)$", re.M)
    for rel in src_dir.relpaths(".py"):
        if src_dir.is_test(rel):
            continue
        text = src_dir.read(rel)
        if "collections" not in text:
            continue
        new = attr_re.sub(r"collections.abc.\1", text)
        new = import_re.sub(fix_import_line, new)
        if new != text:
            src_dir.write(rel, new)
            changed.append(rel)
    return changed
