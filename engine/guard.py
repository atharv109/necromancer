"""Test protection for the revive engine (.kiro/steering/migration-policy.md).

- SourceTree.write refuses to write any file under tests/ or test/, or named
  test_*.py, *_test.py, or conftest.py, and never resolves outside the
  unpacked sdist root.
- snapshot_checksums()/verify_checksums() compare every test file against the
  pristine sdist; a run aborts before its verdict if anything differs.
"""
from __future__ import annotations

import hashlib
from pathlib import Path


class GuardViolation(RuntimeError):
    pass


_TEST_DIR_SEGMENTS = {"tests", "test"}


def is_test_path(rel: str) -> bool:
    parts = Path(rel).parts
    if not parts:
        return False
    base = parts[-1].lower()
    if base == "conftest.py":
        return True
    if base.startswith("test_"):
        return True
    if base.endswith("_test.py"):
        return True
    return any(seg.lower() in _TEST_DIR_SEGMENTS for seg in parts[:-1])


class SourceTree:
    """Write/read view over the unpacked sdist, with the guard enforced."""

    def __init__(self, root: Path):
        self.root = Path(root).resolve()
        if not self.root.is_dir():
            raise GuardViolation(f"source root missing: {self.root}")

    def _resolve(self, rel: str) -> Path:
        p = (self.root / rel).resolve()
        if not p.is_relative_to(self.root):
            raise GuardViolation(f"path escapes source root: {rel!r}")
        return p

    def is_test(self, rel: str) -> bool:
        return is_test_path(rel)

    def write(self, rel: str, content: str) -> str:
        """Guarded write; returns the previous text (for building diffs)."""
        if self.is_test(rel):
            raise GuardViolation(
                f"policy guard: refusing to write test file {rel!r}")
        p = self._resolve(rel)
        old = p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8", newline="")
        return old

    def read(self, rel: str) -> str:
        return self._resolve(rel).read_text(encoding="utf-8", errors="replace")

    def exists(self, rel: str) -> bool:
        return self._resolve(rel).exists()

    _ARTIFACT_SEGMENTS = {"build", "dist", "__pycache__"}

    def relpaths(self, suffix: str = ".py") -> list[str]:
        out = []
        for p in sorted(self.root.rglob("*")):
            if not p.is_file():
                continue
            parts = p.relative_to(self.root).parts
            if any(seg.lower() in self._ARTIFACT_SEGMENTS
                   or seg.endswith(".egg-info") for seg in parts[:-1]):
                continue
            if suffix and not p.name.endswith(suffix):
                continue
            out.append(p.relative_to(self.root).as_posix())
        return out

    def test_files(self) -> list[str]:
        return [rel for rel in self.relpaths("") if self.is_test(rel)]

    def checksums(self) -> dict[str, str]:
        return {
            rel: hashlib.sha256((self.root / rel).read_bytes()).hexdigest()
            for rel in self.test_files()
        }


def verify_checksums(tree: SourceTree, snapshot: dict[str, str]) -> None:
    """Raise GuardViolation if any test file changed since the snapshot."""
    for rel, digest in snapshot.items():
        current = (tree.root / rel)
        if not current.exists():
            raise GuardViolation(
                f"test file {rel!r} was deleted after the pristine sdist snapshot")
        now = hashlib.sha256(current.read_bytes()).hexdigest()
        if now != digest:
            raise GuardViolation(
                f"test file {rel!r} changed after the pristine sdist snapshot")
