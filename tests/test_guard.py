"""Guard unit tests: test-file write protection + checksum tamper detection."""
import pytest

from engine.guard import (GuardViolation, SourceTree, is_test_path,
                          verify_checksums)


def make(tmp_path, files):
    for rel, text in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return SourceTree(tmp_path)


@pytest.mark.parametrize("rel", [
    "tests/x.py", "test/y.py", "tests/sub/a.py", "test_foo.py",
    "pkg/tests/helper.py", "pkg/test/utils.py", "foo_test.py",
    "conftest.py", "pkg/conftest.py",
])
def test_guard_refuses_test_files(tmp_path, rel: str):
    tree = make(tmp_path, {"src/keep.py": "x = 1\n"})
    with pytest.raises(GuardViolation):
        tree.write(rel, "tamper = True\n")
    assert not (tmp_path / rel).exists()


def test_guard_allows_source_files(tmp_path):
    tree = make(tmp_path, {"setup.py": "v = 1\n"})
    old = tree.write("setup.py", "v = 2\n")
    assert old == "v = 1\n"
    assert (tmp_path / "setup.py").read_text(encoding="utf-8") == "v = 2\n"


def test_guard_refuses_escaping_the_source_root(tmp_path):
    tree = make(tmp_path, {"a.py": "x = 1\n"})
    with pytest.raises(GuardViolation):
        tree.write("../outside.py", "boom\n")
    assert not (tmp_path.parent / "outside.py").exists()


def test_checksums_catch_a_changed_test_file(tmp_path):
    tree = make(tmp_path, {"pkg/mod.py": "x = 1\n", "tests/test_a.py": "def test_a(): pass\n"})
    snapshot = tree.checksums()
    assert set(snapshot) == {"tests/test_a.py"}
    (tmp_path / "tests" / "test_a.py").write_text("def test_a(): changed\n", encoding="utf-8")
    with pytest.raises(GuardViolation, match="changed"):
        verify_checksums(tree, snapshot)


def test_checksums_catch_a_deleted_test_file(tmp_path):
    tree = make(tmp_path, {"tests/test_a.py": "a\n"})
    snapshot = tree.checksums()
    (tmp_path / "tests" / "test_a.py").unlink()
    with pytest.raises(GuardViolation, match="deleted"):
        verify_checksums(tree, snapshot)
        verify_checksums(tree, snapshot)
