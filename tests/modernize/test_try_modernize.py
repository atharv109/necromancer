"""Activation / write-containment tests for the tier entry point.

Covers task 9.3 of .kiro/specs/t001-test-modernizer/: the
``engine.modernize.try_modernize`` entry point and its sanctioned, test-only
write path (``_write_test_files`` / ``_restore_test_files`` in
``engine/modernize/__init__.py``).

What is exercised here:

* **Property 6 (hypothesis): Write-set containment** — every path the
  Modernizer touches on disk is a test path for which ``tree.is_test`` is true
  and is contained under ``tree.root``; it never writes a non-test / source
  path and never escapes root. The second clause of the property — when no
  transform matches, every test file is left byte-for-byte unchanged — is
  checked with an already-modern generated set.
* **EXAMPLE (Req 12.1)** — an unresolvable (empty) pristine test set raises
  ``ModernizeError`` before anything is written.
* **EXAMPLE (Req 12.3)** — accepted writes round-trip through UTF-8 with
  non-ASCII content preserved byte-for-byte.
* **EXAMPLE (Req 9.1, 9.2)** — a Verifier rejection restores the pristine
  bytes on disk (the ``_restore_test_files`` seam), complementing task 8.3's
  focus on the Verifier's ``failed_check``.

Test-harness approach (documented per the task's hard constraints):

* ``tree`` is a REAL ``engine.guard.SourceTree`` built over a ``tmp_path``
  directory — the same type the runner hands to ``try_modernize`` — so
  ``is_test`` / ``root`` / path confinement all behave exactly as in
  production. No fake is used.
* ``ctx`` is the real runner shape: ``{"pristine_texts": {rel: text}, "work":
  <dir>, "cname": <str>}``.
* **No Docker.** The only transform that leaves the host is ``TwoToThree``,
  which shells into a ``python:3.12-slim`` container via
  ``engine.sandbox.run_2to3_fixers``. We monkeypatch that one sandbox function
  to a no-op (it leaves the scratch copy untouched, so ``run_2to3_subset``
  reads the bytes back verbatim) — exactly the seam the existing
  ``tests/modernize/test_twoto3.py`` patches. This makes ``two_to_three`` an
  identity step so the host-only transforms drive the whole flow with no
  container. The non-Docker nature of the flow is thereby explicit, not
  assumed.

These tests only read/patch ``engine.modernize`` and ``engine.sandbox``; they
never edit engine code.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

import engine.sandbox as sandbox
from engine.guard import SourceTree
from engine.modernize import ModernizeError, try_modernize


# --------------------------------------------------------------------------- #
# Harness helpers
# --------------------------------------------------------------------------- #
@pytest.fixture(autouse=True)
def _no_docker_two_to_three(monkeypatch):
    """Make the Two_To_Three container step a host-only no-op.

    ``run_2to3_subset`` copies the pristine test files into a scratch dir, calls
    ``sandbox.run_2to3_fixers`` (the Docker boundary), then reads the bytes
    back. Patching that one function to do nothing leaves the scratch copy
    byte-for-byte as written, so the 2to3 transform becomes the identity and the
    whole ``try_modernize`` flow runs on the host with no container.
    """

    def _noop(src_dir, fixers, name):  # pragma: no cover - trivial
        return None

    monkeypatch.setattr(sandbox, "run_2to3_fixers", _noop)


def _build_tree(root: Path, files: dict[str, str]) -> SourceTree:
    """Write ``files`` (``{rel: text}``) under ``root`` and return a SourceTree."""
    for rel, text in files.items():
        dest = root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8", newline="")
    return SourceTree(root)


def _ctx(tree: SourceTree, work: Path, pristine: dict[str, str]) -> dict:
    """Build the runner-shaped context dict."""
    return {"pristine_texts": pristine, "work": work, "cname": "necro-test"}


def _on_disk_bytes(root: Path) -> dict[str, str]:
    """Map every file under ``root`` to its on-disk bytes as a hex-ish repr."""
    out: dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            out[p.relative_to(root).as_posix()] = p.read_bytes().hex()
    return out


# --------------------------------------------------------------------------- #
# Generators for Property 6
# --------------------------------------------------------------------------- #
# A legacy (fixable) test module: uses a unittest alias so AliasRename changes
# it, plus a moved import so MovedImport changes it. Parseable on 3.13.
_LEGACY_TEST = (
    "import unittest\n"
    "import collections\n"
    "\n"
    "\n"
    "class T(unittest.TestCase):\n"
    "    def test_eq(self):\n"
    "        self.assertEquals(1, 1)\n"
    "        x = collections.Mapping\n"
)

# An already-modern test module: no transform matches it, so a run over only
# modern tests yields an empty transforms_applied list and no byte change.
_MODERN_TEST = (
    "import unittest\n"
    "\n"
    "\n"
    "class T(unittest.TestCase):\n"
    "    def test_eq(self):\n"
    "        self.assertEqual(1, 1)\n"
)

# A non-test source module that happens to contain the same aliases/imports a
# transform would rewrite — it must NEVER be written by the Modernizer.
_SOURCE_MODULE = (
    "import collections\n"
    "\n"
    "\n"
    "def helper():\n"
    "    return collections.Mapping\n"
)

# Relative paths the guard classifies as test paths.
_test_rel = st.sampled_from(
    [
        "tests/test_a.py",
        "test/test_b.py",
        "test_top.py",
        "pkg_test.py",
        "conftest.py",
        "tests/sub/test_c.py",
    ]
)

# Relative paths the guard classifies as NON-test (source) paths.
_source_rel = st.sampled_from(
    [
        "pkg/__init__.py",
        "pkg/core.py",
        "src/util.py",
        "setup.py",
        "pkg/models.py",
    ]
)


# --------------------------------------------------------------------------- #
# Property 6: Write-set containment
# --------------------------------------------------------------------------- #
@settings(
    max_examples=100,
    # Each example does real filesystem writes through a SourceTree over a temp
    # dir; per-example disk I/O time is inherently variable (especially on
    # network-backed/OneDrive workspaces) and is not what Property 6 measures,
    # so disable the per-example deadline to prevent a timing-only flake.
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(
    test_rels=st.lists(_test_rel, min_size=1, max_size=4, unique=True),
    source_rels=st.lists(_source_rel, min_size=0, max_size=4, unique=True),
    legacy=st.booleans(),
)
def test_write_set_is_contained_in_test_paths_under_root(
    tmp_path_factory, test_rels, source_rels, legacy
):
    """Feature: t001-test-modernizer, Property 6: Write-set containment

    For any source tree, every path the Modernizer writes is a path for which
    ``tree.is_test`` is true and under ``tree.root``; it never writes a
    non-test / source path and never escapes root. And when no transform
    matches (``legacy`` False -> already-modern tests), every test file is left
    byte-for-byte unchanged.

    Validates: Requirements 1.2, 1.3, 1.4
    """
    root = tmp_path_factory.mktemp("tree")
    work = tmp_path_factory.mktemp("work")

    body = _LEGACY_TEST if legacy else _MODERN_TEST
    test_files = {rel: body for rel in test_rels}
    source_files = {rel: _SOURCE_MODULE for rel in source_rels}

    tree = _build_tree(root, {**test_files, **source_files})
    # The pristine oracle is every .py the tree holds (what the runner passes).
    pristine = {**test_files, **source_files}
    ctx = _ctx(tree, work, pristine)

    before = _on_disk_bytes(root)
    result = try_modernize(tree, ctx)
    after = _on_disk_bytes(root)

    # Paths whose on-disk bytes changed: the realised write set that altered
    # content. Containment requires every such path to be a test path.
    changed = {rel for rel in after if after[rel] != before.get(rel)}

    # (1) Write-set containment: nothing outside the test paths changed, and
    #     every changed path is a test path the guard confirms (Req 1.4).
    for rel in changed:
        assert tree.is_test(rel), f"non-test path written: {rel!r}"
        # Contained under root (no escape): the file resolves inside root.
        resolved = (root / rel).resolve()
        assert resolved.is_relative_to(root.resolve())

    # (2) No source file is ever touched (Req 1.3 — defer to source rules).
    for rel in source_files:
        assert after[rel] == before[rel], f"source file {rel!r} was modified"

    if legacy:
        # Legacy tests match AliasRename + MovedImport, so the run is accepted
        # and the test files were rewritten to their modern form.
        assert result.accepted
        assert set(result.transforms_applied) >= {"alias_rename", "moved_import"}
        for rel in test_files:
            assert "assertEqual(1, 1)" in root.joinpath(rel).read_text(
                encoding="utf-8"
            )
            assert "assertEquals" not in root.joinpath(rel).read_text(
                encoding="utf-8"
            )
    else:
        # (3) No transform matches already-modern tests: empty attribution and
        #     every test file byte-for-byte unchanged (second clause of P6).
        assert result.accepted
        assert result.transforms_applied == []
        for rel in test_files:
            assert after[rel] == before[rel], f"modern test {rel!r} changed"


# --------------------------------------------------------------------------- #
# EXAMPLE (Req 12.1): unresolvable / empty pristine test set raises
# --------------------------------------------------------------------------- #
def test_empty_pristine_test_set_raises_modernize_error(tmp_path):
    """An unresolvable pristine test set raises before any write (Req 12.1)."""
    root = tmp_path / "tree"
    work = tmp_path / "work"
    work.mkdir()
    # Only non-test source files exist in the pristine snapshot.
    tree = _build_tree(root, {"pkg/core.py": _SOURCE_MODULE})
    ctx = _ctx(tree, work, {"pkg/core.py": _SOURCE_MODULE})

    with pytest.raises(ModernizeError) as excinfo:
        try_modernize(tree, ctx)

    assert "pristine test files could not be resolved" in str(excinfo.value)


def test_pristine_texts_with_no_test_keys_raises(tmp_path):
    """A pristine_texts dict containing zero test paths is unresolvable too."""
    root = tmp_path / "tree"
    work = tmp_path / "work"
    work.mkdir()
    tree = _build_tree(root, {"a.py": "x = 1\n", "b/c.py": "y = 2\n"})
    ctx = _ctx(tree, work, {"a.py": "x = 1\n", "b/c.py": "y = 2\n"})

    with pytest.raises(ModernizeError):
        try_modernize(tree, ctx)


# --------------------------------------------------------------------------- #
# EXAMPLE (Req 12.3): accepted writes round-trip through UTF-8 byte-for-byte
# --------------------------------------------------------------------------- #
def test_non_ascii_content_round_trips_through_utf8(tmp_path):
    """Accepted writes preserve non-ASCII content byte-for-byte (Req 12.3).

    The legacy test carries non-ASCII literals (an accented docstring and a
    snowman/emoji string). AliasRename rewrites only the method token, so after
    an accepted modernization the non-ASCII bytes must survive unchanged and
    read back as the exact same UTF-8 text.
    """
    root = tmp_path / "tree"
    work = tmp_path / "work"
    work.mkdir()

    non_ascii = (
        "import unittest\n"
        "\n"
        "\n"
        "class T(unittest.TestCase):\n"
        '    "café — déjà vu ☃ 🧟"\n'
        "    def test_unicode(self):\n"
        "        self.assertEquals('naïve', 'naïve')\n"
        "        self.assertEquals('Ωμέγα', 'Ωμέγα')\n"
    )
    rel = "tests/test_unicode.py"
    tree = _build_tree(root, {rel: non_ascii})
    ctx = _ctx(tree, work, {rel: non_ascii})

    result = try_modernize(tree, ctx)
    assert result.accepted
    assert "alias_rename" in result.transforms_applied

    written = root.joinpath(rel)
    # Round-trips as UTF-8: the file decodes cleanly and the non-ASCII text is
    # preserved exactly (only the alias token changed).
    text = written.read_text(encoding="utf-8")
    assert "café — déjà vu ☃ 🧟" in text
    assert "'naïve'" in text
    assert "'Ωμέγα'" in text
    assert "assertEqual('naïve', 'naïve')" in text
    assert "assertEquals" not in text

    # Byte-for-byte: the exact UTF-8 encoding of the expected modern text.
    expected = non_ascii.replace("assertEquals", "assertEqual")
    assert written.read_bytes() == expected.encode("utf-8")


# --------------------------------------------------------------------------- #
# EXAMPLE (Req 9.1, 9.2): a Verifier rejection restores pristine bytes on disk
# --------------------------------------------------------------------------- #
def test_rejection_restores_pristine_bytes_on_disk(tmp_path, monkeypatch):
    """A rejected modernization leaves every test file at its pristine bytes.

    This exercises the ``_restore_test_files`` seam: we force the Verifier to
    reject by stubbing ``verifier.verify`` to a failed result, then assert the
    on-disk test files are byte-for-byte identical to the pristine source and
    the result names the failed check (Req 9.1, 9.2, 9.3).
    """
    from engine.modernize import verifier
    from engine.modernize.verifier import VerifierResult

    root = tmp_path / "tree"
    work = tmp_path / "work"
    work.mkdir()
    rel = "tests/test_a.py"
    tree = _build_tree(root, {rel: _LEGACY_TEST})
    ctx = _ctx(tree, work, {rel: _LEGACY_TEST})
    pristine_bytes = root.joinpath(rel).read_bytes()

    def _reject(pristine, modernized, transforms_applied, work, name):
        return VerifierResult(
            accepted=False,
            byte_identity_ok=False,
            counts_ok=False,
            literals_ok=False,
            failed_check="byte_identity",
        )

    monkeypatch.setattr(verifier, "verify", _reject)

    result = try_modernize(tree, ctx)

    assert result.accepted is False
    assert result.reason == "byte_identity"
    assert result.transforms_applied == []
    # The rejection restored the pristine bytes: the file on disk is unchanged.
    assert root.joinpath(rel).read_bytes() == pristine_bytes
