"""c001 match decision (Req 5.4, revised 2026-11-28).

A replayed call matches its recording when the two results are equal after
normalization, or when both raised the same exception type: the message may
differ, because CPython rewords builtin errors between 3.8 and 3.13 (e.g.
``max() arg is an empty sequence`` -> ``max() iterable argument is empty``).

Normalization removes two differences that are not behavior:
- install paths: Record installs into /tmp/venv on 3.8, Replay into
  /tmp/.local on 3.13, so any repr that names a file (a module repr) differs;
- NumPy 2 scalar reprs: ``np.float64(5100.0)`` vs NumPy 1's ``5100.0``.
"""
from __future__ import annotations

import re

from engine.behavior.model import RecordedResult

_SITE = re.compile(r"/tmp/(?:venv|\.local)/lib/python3\.\d+/site-packages/")
_NP_SCALAR = re.compile(
    r"\bnp\.(?:float|int|uint|complex|longdouble|clongdouble|str_|bytes_)\d*\(([^()]*)\)")
_NP_BOOL = re.compile(r"\bnp\.(True|False)_")


def normalize(text: str) -> str:
    text = _SITE.sub("<site-packages>/", text)
    text = _NP_BOOL.sub(r"\1", text)
    return _NP_SCALAR.sub(r"\1", text)


def results_match(recorded: RecordedResult, replayed: RecordedResult) -> bool:
    if recorded.kind != replayed.kind:
        return False
    if normalize(recorded.repr) == normalize(replayed.repr):
        return True
    # a raised repr is always "<type name>: <message>" (record._shape_exc)
    return (recorded.kind == "raised"
            and recorded.repr.partition(": ")[0] == replayed.repr.partition(": ")[0])
