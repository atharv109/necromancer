"""Run-event writer: validates every event against the contract schema before
appending it to runs/<run_id>/events.jsonl, and crashes loudly on mismatch
(CONTRACT.md is the interface; nothing invalid may reach the dashboard)."""
from __future__ import annotations

import json
import os
import re
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from jsonschema import Draft202012Validator

REPO = Path(__file__).resolve().parents[1]
_RUNS = REPO / "runs"
_EVENT_SCHEMA = json.loads(
    (REPO / "contract" / "run-event.schema.json").read_text(encoding="utf-8"))


class ContractViolation(RuntimeError):
    pass


class EventWriter:
    def __init__(self, run_id: str, pkg: str):
        self.run_id = run_id
        self.pkg = pkg
        self.dir = _RUNS / run_id
        self.dir.mkdir(parents=True, exist_ok=True)
        self.path = self.dir / "events.jsonl"
        self.seq = 0
        self._validator = Draft202012Validator(_EVENT_SCHEMA)
        self._last_ts: datetime | None = None

    def write(self, type: str, **fields) -> dict:  # noqa: A002
        # ts is written to the millisecond, so compare and bump at that grain:
        # two events in the same millisecond must still print increasing ts.
        now = datetime.now(timezone.utc)
        # The stored `ts` is millisecond-resolution, so compare and advance at
        # that same resolution: truncate to whole milliseconds, then bump by a
        # full millisecond whenever the truncated value does not exceed the last
        # one. A sub-millisecond difference would serialize to the same string
        # and break the strictly-increasing-ts invariant for events written in a
        # tight loop (c001 writes a burst of behavior_call events per run).
        now = now.replace(microsecond=(now.microsecond // 1000) * 1000)
        if self._last_ts is not None and now <= self._last_ts:
            now = self._last_ts + timedelta(milliseconds=1)
        self._last_ts = now
        event = {
            "ts": now.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
            "run_id": self.run_id,
            "seq": self.seq,
            "pkg": self.pkg,
            "type": type,
            **fields,
        }
        errors = sorted(self._validator.iter_errors(event), key=lambda e: e.path)
        if errors:
            details = "; ".join(f"{list(e.path)}: {e.message}" for e in errors)
            raise ContractViolation(
                f"event does not satisfy the contract (type={type!r}): {details}\n"
                f"event={json.dumps(event, ensure_ascii=False)[:2000]}")
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, ensure_ascii=False) + "\n")
        self.seq += 1
        return event


@contextmanager
def _locked(path: Path, stale_s: float = 60.0):
    """Cross-process lock: only one process can create ``<path>.lock``. A lock
    older than ``stale_s`` belongs to a killed run and is taken over."""
    lock = path.with_name(path.name + ".lock")
    while True:
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL))
            break
        except (FileExistsError, PermissionError):
            # PermissionError: Windows, while the holder's unlink is pending
            try:
                if time.time() - lock.stat().st_mtime > stale_s:
                    lock.unlink()
            except OSError:
                pass
            time.sleep(0.05)
    try:
        yield
    finally:
        lock.unlink(missing_ok=True)


def _replace(src: Path, dst: Path, attempts: int = 50) -> None:
    """os.replace, retried while a reader or file sync holds ``dst`` open."""
    for attempt in range(attempts):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(0.1)


def update_packages_index(name: str, version: str, category: str,
                          status: str, run_id: str | None) -> None:
    """Upsert one entry in runs/packages.json (CONTRACT.md's package index)."""
    path = _RUNS / "packages.json"
    with _locked(path):
        _upsert(path, name, version, category, status, run_id)


def _upsert(path: Path, name: str, version: str, category: str,
            status: str, run_id: str | None) -> None:
    entries = []
    if path.exists():
        entries = json.loads(path.read_text(encoding="utf-8"))
    entry = None
    for e in entries:
        if e.get("name") == name:
            entry = e
            break
    if entry is None:
        entry = {"name": name, "version": version, "category": category,
                 "status": status, "latest_run_id": run_id}
        entries.append(entry)
    else:
        if version:
            entry["version"] = version
        entry["category"] = category
        entry["status"] = status
        entry["latest_run_id"] = run_id
    entries.sort(key=lambda e: e["name"].lower())
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as fh:
        json.dump(entries, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    _replace(tmp, path)


def make_run_id(pkg: str, moment: datetime | None = None) -> str:
    moment = moment or datetime.now(timezone.utc)
    safe = re.sub(r"-+", "-", "".join(
        c if c.isalnum() else "-" for c in pkg.lower())).strip("-")
    return f"{moment:%Y-%m-%d-%H%M%S}-{safe[:20]}"
