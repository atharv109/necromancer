"""Store tests: recording round-trip and checksum tamper detection.

Covers c001 Property 10: a stored Recording loads back equal with a verified
checksum, and any single-byte mutation of the stored bytes makes the verified
load raise RecordingTampered. Also the Req 8.2 example: write_recording creates
both files and never overwrites a stored recording.
"""
from __future__ import annotations

import shutil
import uuid

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from engine.behavior import store
from engine.behavior.model import RecordedResult, Recording
from engine.behavior.store import (
    RecordingTampered, load_verified_recording, write_recording)


def _unique_run_id():
    return "c001-store-" + uuid.uuid4().hex[:12]


def _cleanup(run_id):
    shutil.rmtree(store._RUNS / run_id, ignore_errors=True)


_recordings = st.builds(
    Recording,
    module_name=st.from_regex(r"[a-z][a-z0-9_]{0,6}", fullmatch=True),
    kept_calls=st.lists(
        st.tuples(
            st.integers(min_value=1, max_value=50),
            st.text(max_size=10),
            st.builds(RecordedResult,
                      kind=st.sampled_from(["value", "raised"]),
                      repr=st.text(max_size=12))),
        max_size=12).map(lambda xs: tuple(
            sorted({i: (i, c, r) for i, c, r in xs}.values()))),
    dropped_count=st.integers(min_value=0, max_value=20))


# Feature: c001-behavior-match, Property 10: Recording store round-trip and tamper detection
# Validates: Requirements 8.1, 8.3, 8.4
@settings(max_examples=100, deadline=None)
@given(_recordings)
def test_round_trip(recording):
    run_id = _unique_run_id()
    try:
        write_recording(run_id, recording)
        loaded = load_verified_recording(run_id)
        assert loaded == recording
    finally:
        _cleanup(run_id)


# Feature: c001-behavior-match, Property 10: Recording store round-trip and tamper detection
# Validates: Requirements 8.1, 8.3, 8.4
@settings(max_examples=100, deadline=None)
@given(_recordings, st.integers(min_value=0, max_value=10_000))
def test_single_byte_mutation_detected(recording, pos):
    run_id = _unique_run_id()
    try:
        rec_path = write_recording(run_id, recording)
        data = bytearray(rec_path.read_bytes())
        if not data:
            return
        i = pos % len(data)
        data[i] = (data[i] + 1) % 256
        rec_path.write_bytes(bytes(data))
        with pytest.raises(RecordingTampered):
            load_verified_recording(run_id)
    finally:
        _cleanup(run_id)


# EXAMPLE (Req 8.1, 8.2): both files are created and never overwritten.
def test_creates_both_files_and_never_overwrites():
    run_id = _unique_run_id()
    try:
        rec = Recording(module_name="m",
                        kept_calls=((1, "m.f()",
                                     RecordedResult(kind="value", repr="1")),),
                        dropped_count=0)
        rec_path = write_recording(run_id, rec)
        sha_path = rec_path.parent / "recording.sha256"
        assert rec_path.exists() and sha_path.exists()
        assert rec_path.parent.name == "behavior"
        assert rec_path.parent.parent.name == run_id
        with pytest.raises(RecordingTampered):
            write_recording(run_id, rec)  # never overwrites
    finally:
        _cleanup(run_id)


def test_missing_recording_raises():
    with pytest.raises(RecordingTampered):
        load_verified_recording(_unique_run_id())
