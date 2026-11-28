"""Oracle-integrity store for recordings (Req 8).

Persists a Recording under ``runs/<run_id>/behavior/`` beside a SHA-256 checksum,
written once and never overwritten, and verifies that checksum before the
recording is used -- mirroring ``engine.guard.verify_checksums``. A tampered
recording raises ``RecordingTampered`` so no behavior-matched verdict may rest on
it. This module is not a migration rule and defines no RULE_ID.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .model import RecordedResult, Recording

REPO = Path(__file__).resolve().parents[2]
_RUNS = REPO / "runs"


def _behavior_dir(run_id: str) -> Path:
    return _RUNS / run_id / "behavior"


def _serialize(recording: Recording) -> bytes:
    """Serialize a Recording to the on-disk JSONL bytes (one row per Kept_Call).

    The first row is a header carrying ``module_name`` and ``dropped_count`` so
    a round-tripped load reconstructs an equal Recording; the remaining rows are
    the Kept_Calls in index order. Written with a trailing newline per row and
    ``ensure_ascii=False`` so non-ASCII reprs survive.
    """
    lines = [json.dumps(
        {"module_name": recording.module_name,
         "dropped_count": recording.dropped_count},
        ensure_ascii=False, sort_keys=True)]
    for index, call_text, result in recording.kept_calls:
        lines.append(json.dumps(
            {"index": index, "call": call_text,
             "kind": result.kind, "result": result.repr},
            ensure_ascii=False, sort_keys=True))
    return ("\n".join(lines) + "\n").encode("utf-8")


def _deserialize(data: bytes) -> Recording:
    rows = [json.loads(ln) for ln in data.decode("utf-8").split("\n") if ln.strip()]
    if not rows:
        raise RecordingTampered("recording is empty")
    header = rows[0]
    kept = tuple(
        (int(r["index"]), str(r["call"]),
         RecordedResult(kind=str(r["kind"]), repr=str(r["result"])))
        for r in rows[1:])
    return Recording(module_name=str(header["module_name"]),
                     kept_calls=kept,
                     dropped_count=int(header["dropped_count"]))


class RecordingTampered(RuntimeError):
    """Raised when a stored recording's bytes no longer match its checksum."""


def write_recording(run_id: str, recording: Recording) -> Path:
    """Serialize a Recording and its checksum under runs/<run_id>/behavior/.

    Writes ``recording.jsonl`` (one JSON row per Kept_Call in index order, plus
    a header row) and a sibling ``recording.sha256`` holding the SHA-256 of the
    recording bytes. Both are written ONCE and never overwritten (Req 8.1, 8.2):
    a second call for a run that already has a stored recording raises.
    """
    behavior = _behavior_dir(run_id)
    behavior.mkdir(parents=True, exist_ok=True)
    rec_path = behavior / "recording.jsonl"
    sha_path = behavior / "recording.sha256"
    if rec_path.exists() or sha_path.exists():
        raise RecordingTampered(
            f"a recording already exists under {behavior}; it is never overwritten")
    data = _serialize(recording)
    digest = hashlib.sha256(data).hexdigest()
    rec_path.write_bytes(data)
    sha_path.write_text(digest + "\n", encoding="utf-8")
    return rec_path


def load_verified_recording(run_id: str) -> Recording:
    """Re-read a Recording and verify its checksum, raising on any mismatch.

    Recomputes the SHA-256 of ``recording.jsonl`` and raises ``RecordingTampered``
    unless it equals the digest stored in ``recording.sha256`` -- mirroring
    ``engine.guard.verify_checksums`` (Req 8.3). A mismatch means no
    ``revived (behavior-matched)`` verdict may rest on this recording (Req 8.4).
    """
    behavior = _behavior_dir(run_id)
    rec_path = behavior / "recording.jsonl"
    sha_path = behavior / "recording.sha256"
    if not rec_path.exists() or not sha_path.exists():
        raise RecordingTampered(f"no stored recording under {behavior}")
    data = rec_path.read_bytes()
    now = hashlib.sha256(data).hexdigest()
    stored = sha_path.read_text(encoding="utf-8").strip()
    if now != stored:
        raise RecordingTampered(
            f"recording checksum mismatch under {behavior}: "
            f"recomputed {now} != stored {stored}")
    return _deserialize(data)
