"""Engine-side tests for r011-pkg-resources (tasks 10-13 of its tasks.md).

These are the engine's own tests for the migration rule, not a revived
package's tests - the migration policy's "never edit tests" rule does not apply
to this file. This module (task 10.1) establishes the shared harness: the
`tree(tmp_path, files)` helper reused from `tests/rules/test_r009_distutils_setup.py`,
the registry lookup of r011, a write-recording `SourceTree` double so test-path
writes and the changed-iff-written invariant can be asserted, and a smoke test
that makes the module runnable now. The behavioral tests (matcher, the two
tiers, the Refuse_Path, policy edges) are added in tasks 10.2-13.
"""
from engine.guard import SourceTree
from engine.rules import RULES

R011 = next(r for r in RULES if r.RULE_ID == "MR-2026-011-pkg-resources")


def tree(tmp_path, files):
    """Write the given {relpath: text} files and return a SourceTree."""
    for rel, text in files.items():
        dest = tmp_path / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8", newline="")
    return SourceTree(tmp_path)


class RecordingSourceTree(SourceTree):
    """A SourceTree that records every `write` it performs.

    It delegates to the guarded `SourceTree.write` (so a write to a test path
    still raises GuardViolation and real bytes are written), but appends each
    written relpath to `self.writes`. This lets the behavioral tests assert
    the changed-iff-written invariant (every reported change was written and
    every write is reported) and that the rule never writes a test path.
    """

    def __init__(self, root):
        super().__init__(root)
        self.writes = []

    def write(self, rel, content):
        old = super().write(rel, content)
        self.writes.append(rel)
        return old


def recording_tree(tmp_path, files):
    """Like `tree`, but return a write-recording SourceTree double."""
    for rel, text in files.items():
        dest = tmp_path / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8", newline="")
    return RecordingSourceTree(tmp_path)


# --- smoke test: the rule resolves from the registry with the spec's identity --

def test_rule_identity():
    assert R011.RULE_ID == "MR-2026-011-pkg-resources"
    assert R011.TITLE == (
        "pkg_resources removed from setuptools -> stdlib rewrite (Tier 1) or "
        "setuptools<82 pin (Tier 2)"
    )
    assert R011.SPEC_PATH == ".kiro/specs/r011-pkg-resources/"

# --- task 10.2: matcher and file-aware gating by example ---------------------

from engine.rules import first_matching_rule

PKG_RESOURCES_ERR = "ModuleNotFoundError: No module named 'pkg_resources'"
SUBMODULE_ERR = "ModuleNotFoundError: No module named 'pkg_resources.extern'"
SOURCE_OWNER = "src/pkg/core.py"
TEST_OWNER = "tests/test_x.py"


def test_matches_true_for_pkg_resources_error_with_source_owner():
    # Req 1.1, 5.2: a missing-pkg_resources error on a package-source owner.
    assert R011.matches(PKG_RESOURCES_ERR, SOURCE_OWNER) is True


def test_matches_true_for_submodule_form_reduced_to_top_level():
    # Req 1.4: `pkg_resources.extern` reduces to top-level `pkg_resources`.
    assert R011.matches(SUBMODULE_ERR, SOURCE_OWNER) is True


def test_matches_true_for_source_owner_when_owner_file_is_none():
    # Req 5.4: documented fallback claims the error when the owner is unknown.
    assert R011.matches(PKG_RESOURCES_ERR, None) is True


def test_matches_false_for_test_file_owner():
    # Req 1.2, 5.3: a test-file pkg_resources import is left unedited.
    assert R011.matches(PKG_RESOURCES_ERR, TEST_OWNER) is False


def test_matches_false_for_unrelated_module_error():
    # Req 1.3: a different quoted top-level is not a pkg_resources error.
    assert R011.matches("ModuleNotFoundError: No module named 'numpy'",
                         SOURCE_OWNER) is False


def test_matches_false_for_non_module_error():
    # Req 1.3: an unrelated failure shape is not claimed.
    assert R011.matches("ValueError: invalid mode: 'U'", SOURCE_OWNER) is False


def test_matches_callable_with_one_and_two_arguments():
    # Req 5.1, 5.4: the two-parameter matcher is callable with one argument
    # (owner_file defaulting to the None fallback) and with two.
    assert R011.matches(PKG_RESOURCES_ERR) is True
    assert R011.matches(PKG_RESOURCES_ERR, SOURCE_OWNER) is True


def test_first_matching_rule_selects_r011_for_source_owner():
    # Req 5.1, 5.2: the shared selector forwards the owner and picks r011.
    assert first_matching_rule(PKG_RESOURCES_ERR, SOURCE_OWNER) is R011


def test_first_matching_rule_does_not_select_r011_for_test_owner():
    # Req 5.3: a test-file owner declines r011 (another rule, or none, is used).
    assert first_matching_rule(PKG_RESOURCES_ERR, TEST_OWNER) is not R011

# --- task 11.1: Tier-1 metadata rewrites by example --------------------------
#
# These tests drive the whole Tier-1 path end to end: build a SourceTree with the
# `tree()` helper, call `R011.apply(src_dir, ctx=...)` with the owner file and the
# missing-pkg_resources error, then read the rewritten source back from the tree
# (`src_dir.read(owner)`) and assert its exact content. They cover the three
# metadata rewrites (`get_distribution(X).version`, single-literal `require(X)`,
# and both `iter_entry_points` shapes) in BOTH the qualified
# (`import pkg_resources` / `pkg_resources.foo(...)`) and direct
# (`from pkg_resources import foo` / `foo(...)`) import forms. For the
# "same entry points selected on Python 3.13" assertion we assert the rewritten
# expression text equals the expected `entry_points` / comprehension form (a
# textual/structural equivalence) rather than executing package entry points.

PKG_ERR = "No module named 'pkg_resources'"


def _apply_and_read(src_dir, owner):
    """Run r011's apply for `owner` and return (changed, rewritten source)."""
    changed = R011.apply(
        src_dir, ctx={"owner_file": owner, "first_error": PKG_ERR}
    )
    return changed, src_dir.read(owner)


# --- get_distribution(X).version -> importlib.metadata.version(X) (Req 2.2) ---

def test_get_distribution_version_qualified_import(tmp_path):
    # Req 2.1, 2.2, 2.6: qualified form `pkg_resources.get_distribution(X).version`
    # becomes `importlib.metadata.version(X)`, `import importlib.metadata` is added
    # and the `pkg_resources` import is removed; the file is reported changed.
    owner = "src/pkg/_version.py"
    src = (
        "import pkg_resources\n"
        "\n"
        '__version__ = pkg_resources.get_distribution("pkg").version\n'
    )
    src_dir = tree(tmp_path, {owner: src})

    changed, new = _apply_and_read(src_dir, owner)

    assert changed == [owner]
    assert new == (
        "import importlib.metadata\n"
        "\n"
        '__version__ = importlib.metadata.version("pkg")\n'
    )
    assert "pkg_resources" not in new
    assert "import importlib.metadata" in new


def test_get_distribution_version_direct_import(tmp_path):
    # Req 2.1, 2.2: direct form `from pkg_resources import get_distribution` /
    # `get_distribution(X).version` -> `importlib.metadata.version(X)`, the
    # stdlib import added and the dead `from pkg_resources import ...` removed.
    owner = "mypkg/meta.py"
    src = (
        "from pkg_resources import get_distribution\n"
        "\n"
        'version = get_distribution("mypkg").version\n'
    )
    src_dir = tree(tmp_path, {owner: src})

    changed, new = _apply_and_read(src_dir, owner)

    assert changed == [owner]
    assert new == (
        "import importlib.metadata\n"
        "\n"
        'version = importlib.metadata.version("mypkg")\n'
    )
    assert "pkg_resources" not in new


# --- a reducible single-literal require(X) -> importlib.metadata.version(X) ---
#     (Req 2.3)

def test_require_single_literal_qualified_import(tmp_path):
    # Req 2.3: a single-literal `pkg_resources.require(X)` reduces to
    # `importlib.metadata.version(X)` (qualified form).
    owner = "src/pkg/boot.py"
    src = (
        "import pkg_resources\n"
        "\n"
        'pkg_resources.require("some-dist")\n'
    )
    src_dir = tree(tmp_path, {owner: src})

    changed, new = _apply_and_read(src_dir, owner)

    assert changed == [owner]
    assert new == (
        "import importlib.metadata\n"
        "\n"
        'importlib.metadata.version("some-dist")\n'
    )
    assert "pkg_resources" not in new


def test_require_single_literal_direct_import(tmp_path):
    # Req 2.3: single-literal `require(X)` via a direct import reduces the same way.
    owner = "mypkg/startup.py"
    src = (
        "from pkg_resources import require\n"
        "\n"
        'require("some-dist")\n'
    )
    src_dir = tree(tmp_path, {owner: src})

    changed, new = _apply_and_read(src_dir, owner)

    assert changed == [owner]
    assert new == (
        "import importlib.metadata\n"
        "\n"
        'importlib.metadata.version("some-dist")\n'
    )
    assert "pkg_resources" not in new


# --- iter_entry_points(group) -> entry_points(group=group) (Req 2.4) ---------

def test_iter_entry_points_group_only_qualified_import(tmp_path):
    # Req 2.4: `pkg_resources.iter_entry_points(group)` ->
    # `importlib.metadata.entry_points(group=group)`. Asserting the rewritten
    # expression text equals the expected 3.13 entry_points-selection form is a
    # structural statement that the SAME entry points are selected on Python 3.13.
    owner = "src/pkg/plugins.py"
    src = (
        "import pkg_resources\n"
        "\n"
        'eps = list(pkg_resources.iter_entry_points("mypkg.plugins"))\n'
    )
    src_dir = tree(tmp_path, {owner: src})

    changed, new = _apply_and_read(src_dir, owner)

    assert changed == [owner]
    assert new == (
        "import importlib.metadata\n"
        "\n"
        'eps = list(importlib.metadata.entry_points(group="mypkg.plugins"))\n'
    )
    assert "pkg_resources" not in new


def test_iter_entry_points_group_only_direct_import(tmp_path):
    # Req 2.4: the same group-only selection via a direct import.
    owner = "mypkg/load.py"
    src = (
        "from pkg_resources import iter_entry_points\n"
        "\n"
        'eps = list(iter_entry_points("mypkg.plugins"))\n'
    )
    src_dir = tree(tmp_path, {owner: src})

    changed, new = _apply_and_read(src_dir, owner)

    assert changed == [owner]
    assert new == (
        "import importlib.metadata\n"
        "\n"
        'eps = list(importlib.metadata.entry_points(group="mypkg.plugins"))\n'
    )
    assert "pkg_resources" not in new


# --- iter_entry_points(group, name) -> name-filtered comprehension (Req 2.4) --

def test_iter_entry_points_group_and_name_qualified_import(tmp_path):
    # Req 2.4: `pkg_resources.iter_entry_points(group, name)` ->
    # `[e for e in importlib.metadata.entry_points(group=group) if e.name == name]`.
    # The comprehension filters entry_points(group=...) by `e.name == name`, which
    # selects exactly the same entry points the two-argument iter_entry_points
    # selected on Python 3.13 -- asserted here as the exact rewritten text.
    owner = "src/pkg/plugins.py"
    src = (
        "import pkg_resources\n"
        "\n"
        'ep = next(pkg_resources.iter_entry_points("mypkg.plugins", "default"))\n'
    )
    src_dir = tree(tmp_path, {owner: src})

    changed, new = _apply_and_read(src_dir, owner)

    assert changed == [owner]
    assert new == (
        "import importlib.metadata\n"
        "\n"
        "ep = next([e for e in importlib.metadata.entry_points"
        '(group="mypkg.plugins") if e.name == "default"])\n'
    )
    assert "pkg_resources" not in new


def test_iter_entry_points_group_and_name_direct_import(tmp_path):
    # Req 2.4: the name-filtered comprehension via a direct import form.
    owner = "mypkg/load.py"
    src = (
        "from pkg_resources import iter_entry_points\n"
        "\n"
        'ep = next(iter_entry_points("mypkg.plugins", "default"))\n'
    )
    src_dir = tree(tmp_path, {owner: src})

    changed, new = _apply_and_read(src_dir, owner)

    assert changed == [owner]
    assert new == (
        "import importlib.metadata\n"
        "\n"
        "ep = next([e for e in importlib.metadata.entry_points"
        '(group="mypkg.plugins") if e.name == "default"])\n'
    )
    assert "pkg_resources" not in new

# --- task 11.2: resource rewrites and the resource_filename caveat -----------
#
# The resource rewrites are the second half of the Tier-1 use set: both read a
# named resource out of a package, but differ in what they return --
# `resource_string` returns the bytes and `resource_stream` returns an open
# binary stream. The `importlib.resources` targets preserve each: `.read_bytes()`
# yields the same bytes and `.open("rb")` yields the same binary stream, so the
# rewritten expression text asserted below is a structural statement that the
# runtime result is identical. Both metadata (`importlib.metadata`) and resource
# (`importlib.resources`) rewrites share the apply+read-back pattern and the
# `_apply_and_read` helper from task 11.1. The resource rewrites add
# `import importlib.resources` (not `importlib.metadata`), which these tests also
# assert.
#
# The `resource_filename` caveat (Req 2.5, 3.2): `resource_filename` returns a
# path valid for the life of the process, while the `importlib.resources` path
# form (`as_file(...)`) only guarantees the path inside a `with` block. A use
# whose returned path must outlive a `with` scope therefore cannot be mapped to
# an identical runtime result by a span-local edit, so the whole file falls to
# Tier 2 (a `setuptools<82` pin) rather than receiving a lossy rewrite. The last
# two tests observe that fall directly: the source file is left byte-for-byte
# unchanged while the package's `setup.py` gains the pin, and -- with no editable
# metadata to pin -- the rule refuses and changes nothing at all.


# --- resource_string(pkg, name) -> ...files(pkg).joinpath(name).read_bytes() --
#     (Req 2.5)

def test_resource_string_qualified_import(tmp_path):
    # Req 2.1, 2.5, 2.6: qualified `pkg_resources.resource_string(pkg, name)` ->
    # `importlib.resources.files(pkg).joinpath(name).read_bytes()`, with
    # `import importlib.resources` added (not importlib.metadata) and the
    # pkg_resources import removed; the file is reported changed.
    owner = "src/pkg/data.py"
    src = (
        "import pkg_resources\n"
        "\n"
        'blob = pkg_resources.resource_string("pkg", "data/table.bin")\n'
    )
    src_dir = tree(tmp_path, {owner: src})

    changed, new = _apply_and_read(src_dir, owner)

    assert changed == [owner]
    assert new == (
        "import importlib.resources\n"
        "\n"
        'blob = importlib.resources.files("pkg").joinpath'
        '("data/table.bin").read_bytes()\n'
    )
    assert "pkg_resources" not in new
    assert "import importlib.resources" in new
    assert "import importlib.metadata" not in new


def test_resource_string_direct_import(tmp_path):
    # Req 2.5: direct form `from pkg_resources import resource_string` /
    # `resource_string(pkg, name)` rewrites to the same read_bytes() form, with
    # the stdlib import added and the dead `from pkg_resources import ...` removed.
    owner = "mypkg/assets.py"
    src = (
        "from pkg_resources import resource_string\n"
        "\n"
        'blob = resource_string("mypkg", "assets/logo.png")\n'
    )
    src_dir = tree(tmp_path, {owner: src})

    changed, new = _apply_and_read(src_dir, owner)

    assert changed == [owner]
    assert new == (
        "import importlib.resources\n"
        "\n"
        'blob = importlib.resources.files("mypkg").joinpath'
        '("assets/logo.png").read_bytes()\n'
    )
    assert "pkg_resources" not in new
    assert "import importlib.resources" in new


# --- resource_stream(pkg, name) -> ...files(pkg).joinpath(name).open("rb") ----
#     (Req 2.5)

def test_resource_stream_qualified_import(tmp_path):
    # Req 2.5: qualified `pkg_resources.resource_stream(pkg, name)` ->
    # `importlib.resources.files(pkg).joinpath(name).open("rb")` (a binary
    # stream, matching the original return type), with `import importlib.resources`
    # added and the pkg_resources import removed.
    owner = "src/pkg/stream.py"
    src = (
        "import pkg_resources\n"
        "\n"
        'fh = pkg_resources.resource_stream("pkg", "data/table.bin")\n'
    )
    src_dir = tree(tmp_path, {owner: src})

    changed, new = _apply_and_read(src_dir, owner)

    assert changed == [owner]
    assert new == (
        "import importlib.resources\n"
        "\n"
        'fh = importlib.resources.files("pkg").joinpath'
        '("data/table.bin").open("rb")\n'
    )
    assert "pkg_resources" not in new
    assert "import importlib.resources" in new
    assert "import importlib.metadata" not in new


def test_resource_stream_direct_import(tmp_path):
    # Req 2.5: the binary-stream rewrite via a direct import form.
    owner = "mypkg/reader.py"
    src = (
        "from pkg_resources import resource_stream\n"
        "\n"
        'fh = resource_stream("mypkg", "assets/logo.png")\n'
    )
    src_dir = tree(tmp_path, {owner: src})

    changed, new = _apply_and_read(src_dir, owner)

    assert changed == [owner]
    assert new == (
        "import importlib.resources\n"
        "\n"
        'fh = importlib.resources.files("mypkg").joinpath'
        '("assets/logo.png").open("rb")\n'
    )
    assert "pkg_resources" not in new
    assert "import importlib.resources" in new


# --- the resource_filename caveat: a lifetime-sensitive use falls to Tier 2 ---
#     (Req 2.5, 3.2)

def test_resource_filename_outliving_with_scope_falls_to_tier2(tmp_path):
    # Req 2.5, 3.2: `resource_filename` returns a path valid for the life of the
    # process. Here the returned path is bound to `cfg_path` and USED AFTER the
    # `with` block closes (the `open(cfg_path)` on the last line), so the path
    # must outlive any `with` scope. The `importlib.resources` path form only
    # guarantees a valid path inside a `with as_file(...)` block, so no
    # span-local, byte-preserving edit can reproduce identical semantics. The
    # identical-result mapping cannot be constructed, so the WHOLE file is
    # non-Tier-1 and r011 falls to Tier 2: it makes NO source rewrite and instead
    # pins `setuptools<82` in the editable build metadata.
    #
    # The tree pairs the source file with a setup.py carrying an install_requires
    # list literal, making the Tier-2 fall directly observable: the source file
    # is unchanged, and setup.py gains the pin appended to the existing list.
    owner = "src/pkg/config.py"
    src = (
        "import pkg_resources\n"
        "\n"
        "def load():\n"
        '    cfg_path = pkg_resources.resource_filename("pkg", "config.ini")\n'
        "    with suppress_errors():\n"
        "        prepare()\n"
        "    return open(cfg_path).read()\n"
    )
    setup_py = (
        "from setuptools import setup\n"
        "\n"
        "setup(\n"
        '    name="pkg",\n'
        '    install_requires=["click"],\n'
        ")\n"
    )
    src_dir = tree(tmp_path, {owner: src, "setup.py": setup_py})

    changed = R011.apply(
        src_dir, ctx={"owner_file": owner, "first_error": PKG_ERR}
    )

    # Tier 2: the source file is NOT rewritten (byte-for-byte unchanged, still
    # importing and using pkg_resources), and only setup.py is reported changed.
    assert changed == ["setup.py"]
    assert src_dir.read(owner) == src
    assert "pkg_resources" in src_dir.read(owner)

    # setup.py gains `setuptools<82` appended to the existing install_requires
    # list, with the pre-existing entry preserved and every other line intact.
    assert src_dir.read("setup.py") == (
        "from setuptools import setup\n"
        "\n"
        "setup(\n"
        '    name="pkg",\n'
        '    install_requires=["click", "setuptools<82"],\n'
        ")\n"
    )


def test_resource_filename_caveat_refuses_when_no_metadata(tmp_path):
    # Req 3.2, plus the Refuse_Path: the same lifetime-sensitive resource_filename
    # use drops the file to Tier 2, but with NO editable build metadata (no
    # setup.py / setup.cfg / pyproject.toml and no setup(...) call to add one to)
    # there is nowhere to add the pin. The rule refuses: it makes no source
    # rewrite, creates no metadata file, reports an empty changed list, and leaves
    # the tree byte-for-byte unchanged.
    owner = "mypkg/config.py"
    src = (
        "import pkg_resources\n"
        "\n"
        "def load():\n"
        '    cfg_path = pkg_resources.resource_filename("mypkg", "config.ini")\n'
        "    with suppress_errors():\n"
        "        prepare()\n"
        "    return open(cfg_path).read()\n"
    )
    src_dir = tree(tmp_path, {owner: src})

    changed = R011.apply(
        src_dir, ctx={"owner_file": owner, "first_error": PKG_ERR}
    )

    assert changed == []
    assert src_dir.read(owner) == src
    assert not src_dir.exists("setup.py")
    assert not src_dir.exists("setup.cfg")
    assert not src_dir.exists("pyproject.toml")

# --- task 11.3: import handling, byte preservation, and unchanged reporting ---
#
# These tests pin down three things the Tier-1 rewrite must get exactly right
# beyond producing the correct replacement expression (covered in 11.1/11.2):
#
# 1. Import handling. The stdlib imports are added by WHICH rewrite fired, not
#    by a fixed pair: a file that uses only a metadata member gains
#    `importlib.metadata` but NOT `importlib.resources`, and a file that uses
#    only a resource member gains `importlib.resources` but NOT
#    `importlib.metadata` (Req 2.1, 3.3). The addition is idempotent: a file that
#    already imports the needed stdlib module does not get a duplicate (Req 3.3).
#    The `pkg_resources` import is removed ONLY when no `pkg_resources` use
#    remains after the rewrites (Req 2.1).
#
# 2. Byte preservation. Every byte outside the rewritten `pkg_resources`
#    expressions and the edited import lines is identical before and after
#    `apply`: a module docstring, unrelated imports, comments, blank lines, and
#    an unrelated function body are reproduced exactly (Req 3.1, 8.1).
#
# 3. Unchanged reporting. A file whose text is identical after `apply` is
#    reported with an empty changed list and nothing is written -- asserted with
#    a RecordingSourceTree so the absence of any write is observable (Req 3.4).


def _recording_apply_and_read(src_dir, owner):
    """Run r011's apply for `owner` on a RecordingSourceTree; return (changed, writes, text)."""
    changed = R011.apply(
        src_dir, ctx={"owner_file": owner, "first_error": PKG_ERR}
    )
    return changed, list(src_dir.writes), src_dir.read(owner)


# --- imports added only for the rewrite that fired (Req 2.1, 3.3) -------------

def test_metadata_rewrite_adds_only_importlib_metadata(tmp_path):
    # Req 2.1, 3.3: a file whose only use is `get_distribution(X).version`
    # (a metadata rewrite) gains `import importlib.metadata` and NOT
    # `import importlib.resources` -- the resource import no rewrite uses is never
    # added.
    owner = "src/pkg/_version.py"
    src = (
        "import pkg_resources\n"
        "\n"
        '__version__ = pkg_resources.get_distribution("pkg").version\n'
    )
    src_dir = tree(tmp_path, {owner: src})

    changed, new = _apply_and_read(src_dir, owner)

    assert changed == [owner]
    assert "import importlib.metadata" in new
    assert "import importlib.resources" not in new


def test_resource_rewrite_adds_only_importlib_resources(tmp_path):
    # Req 2.1, 3.3: a file whose only use is `resource_string(pkg, name)`
    # (a resource rewrite) gains `import importlib.resources` and NOT
    # `import importlib.metadata`.
    owner = "src/pkg/data.py"
    src = (
        "import pkg_resources\n"
        "\n"
        'blob = pkg_resources.resource_string("pkg", "data/table.bin")\n'
    )
    src_dir = tree(tmp_path, {owner: src})

    changed, new = _apply_and_read(src_dir, owner)

    assert changed == [owner]
    assert "import importlib.resources" in new
    assert "import importlib.metadata" not in new


# --- idempotent import addition: no duplicate when already present (Req 3.3) --

def test_stdlib_import_not_duplicated_when_already_present(tmp_path):
    # Req 3.3: a file that already has `import importlib.metadata` does not get a
    # second one when the metadata rewrite fires -- the import addition is
    # idempotent. The pre-existing import line is preserved and the
    # `pkg_resources` import is removed; exactly one `importlib.metadata` import
    # remains.
    owner = "src/pkg/_version.py"
    src = (
        "import importlib.metadata\n"
        "import pkg_resources\n"
        "\n"
        '__version__ = pkg_resources.get_distribution("pkg").version\n'
    )
    src_dir = tree(tmp_path, {owner: src})

    changed, new = _apply_and_read(src_dir, owner)

    assert changed == [owner]
    assert new == (
        "import importlib.metadata\n"
        "\n"
        '__version__ = importlib.metadata.version("pkg")\n'
    )
    # Exactly one importlib.metadata import -- the pre-existing one, no duplicate.
    assert new.count("import importlib.metadata") == 1
    assert "pkg_resources" not in new


def test_resource_import_not_duplicated_when_already_present(tmp_path):
    # Req 3.3: the same idempotence for the resource import -- a file that already
    # imports `importlib.resources` gains no duplicate when the resource rewrite
    # fires.
    owner = "src/pkg/data.py"
    src = (
        "import importlib.resources\n"
        "import pkg_resources\n"
        "\n"
        'blob = pkg_resources.resource_string("pkg", "data/table.bin")\n'
    )
    src_dir = tree(tmp_path, {owner: src})

    changed, new = _apply_and_read(src_dir, owner)

    assert changed == [owner]
    assert new.count("import importlib.resources") == 1
    assert "pkg_resources" not in new


# --- the pkg_resources import is removed only when no use remains (Req 2.1) ---

def test_pkg_resources_import_removed_only_when_no_use_remains(tmp_path):
    # Req 2.1: in a fully-rewritten Tier-1 file no `pkg_resources` use remains, so
    # the now-dead `import pkg_resources` statement is removed entirely -- the
    # word `pkg_resources` appears nowhere in the result. Two metadata uses are
    # rewritten here so the "no use remains" condition is exercised across more
    # than one edited span before the single import line is dropped.
    owner = "src/pkg/meta.py"
    src = (
        "import pkg_resources\n"
        "\n"
        '__version__ = pkg_resources.get_distribution("pkg").version\n'
        'eps = list(pkg_resources.iter_entry_points("pkg.plugins"))\n'
    )
    src_dir = tree(tmp_path, {owner: src})

    changed, new = _apply_and_read(src_dir, owner)

    assert changed == [owner]
    assert new == (
        "import importlib.metadata\n"
        "\n"
        '__version__ = importlib.metadata.version("pkg")\n'
        'eps = list(importlib.metadata.entry_points(group="pkg.plugins"))\n'
    )
    assert "pkg_resources" not in new
    # The dead import line is gone, not left as a blank remnant.
    assert "import pkg_resources" not in new


# --- byte preservation: every unrelated byte survives unchanged (Req 3.1, 8.1) -

def test_tier1_preserves_every_unrelated_byte(tmp_path):
    # Req 3.1, 8.1: construct a file with distinctive surrounding content -- a
    # module docstring, an unrelated stdlib import, a comment, blank lines, and an
    # unrelated function -- and assert each of those regions is byte-identical
    # after apply, with ONLY the pkg_resources expression rewritten and the
    # import lines edited. The assertions below slice the result into its three
    # kinds of region: (a) the header/docstring/unrelated-import block before the
    # pkg_resources import, (b) the single rewritten expression, and (c) the
    # trailing comment/blank-line/function block -- and check (a) and (c) are
    # reproduced verbatim.
    owner = "src/pkg/core.py"
    header = (
        '"""Core module.\n'
        "\n"
        "This docstring, its blank line above, and the unrelated import below\n"
        'must all survive the rewrite byte-for-byte.\n'
        '"""\n'
        "import os\n"
    )
    tail = (
        "\n"
        "# an unrelated comment that must be preserved exactly\n"
        "\n"
        "def unrelated(a, b):\n"
        "    # a nested comment, two blank lines of body spacing follow\n"
        "\n"
        "\n"
        "    return os.path.join(str(a), str(b))\n"
    )
    src = (
        header
        + "import pkg_resources\n"
        + "\n"
        + '__version__ = pkg_resources.get_distribution("pkg").version\n'
        + tail
    )
    src_dir = tree(tmp_path, {owner: src})

    changed, new = _apply_and_read(src_dir, owner)

    assert changed == [owner]

    # (a) The header block -- docstring, its internal blank line, and the
    # unrelated `import os` -- is reproduced byte-for-byte at the start. The
    # added `import importlib.metadata` is inserted AFTER the import block, so the
    # header prefix is untouched.
    assert new.startswith(header)

    # (c) The trailing block -- comment, blank lines, and the unrelated function
    # (whose body, nested comment, and internal blank lines are all unrelated to
    # pkg_resources) -- is reproduced byte-for-byte at the end.
    assert new.endswith(tail)

    # (b) Only the pkg_resources expression and the import lines changed: the
    # rewritten expression is present, and no pkg_resources token remains.
    assert '__version__ = importlib.metadata.version("pkg")\n' in new
    assert "pkg_resources" not in new
    assert "import importlib.metadata" in new

    # Whole-file assertion: the result is exactly the header, the added stdlib
    # import, the (unchanged) blank line, the rewritten expression, and the tail
    # -- with the original `import pkg_resources` line removed. This pins every
    # byte, not just the endpoints.
    assert new == (
        header
        + "import importlib.metadata\n"
        + "\n"
        + '__version__ = importlib.metadata.version("pkg")\n'
        + tail
    )


# --- a file left textually unchanged is reported unchanged, no write (Req 3.4) -

def test_file_unchanged_is_reported_unchanged_with_no_write(tmp_path):
    # Req 3.4: a file whose only `pkg_resources` presence is a lifetime-sensitive
    # `resource_filename` use (non-Tier-1) with NO editable build metadata falls
    # to Tier 2 and then the Refuse_Path: no source rewrite is possible and there
    # is nowhere to add the pin, so the file's text is identical after apply.
    # Using a RecordingSourceTree makes the absence of any write observable: the
    # changed list is empty, NO write was recorded, and the owner's bytes are
    # unchanged.
    owner = "mypkg/config.py"
    src = (
        "import pkg_resources\n"
        "\n"
        "def load():\n"
        '    cfg_path = pkg_resources.resource_filename("mypkg", "config.ini")\n'
        "    with suppress_errors():\n"
        "        prepare()\n"
        "    return open(cfg_path).read()\n"
    )
    src_dir = recording_tree(tmp_path, {owner: src})

    changed, writes, new = _recording_apply_and_read(src_dir, owner)

    assert changed == []
    assert writes == []
    assert new == src
    assert "pkg_resources" in new

# --- task 12: Tier 2 pin and the one-tier-per-file invariant by example ------
#
# These tests drive the whole Tier-2 path end to end for a file that uses a
# NON-Tier-1 `pkg_resources` member (`pkg_resources.working_set`, an attribute
# accessed as a value -- outside the Tier_1_Rewrite_Set). Such a file makes NO
# source rewrite; instead r011 adds the Tier_2_Pin `setuptools<82` to the
# package's `install_requires`, reusing r010's narrow, static, dedupe-aware
# metadata editing. The tests cover the three metadata formats (append to an
# existing list in `setup.py` / `setup.cfg` / `pyproject.toml`, preserving other
# entries -- Req 4.1), the no-`install_requires` insert into a `setup(...)` call
# (Req 4.5), the dedupe of an already-declared `setuptools` entry (Req 4.2), and
# the one-tier-per-file invariant: a file mixing a Tier-1 member AND a non-Tier-1
# member goes entirely to Tier 2, never both tiers (Req 8.3).
#
# For each metadata format the source file is asserted byte-for-byte unchanged
# (still importing and using pkg_resources) and the metadata file is asserted to
# have gained `setuptools<82` with every pre-existing entry preserved; `changed`
# lists the metadata relpath, never the source.

# A source file whose only `pkg_resources` use is the non-Tier-1 attribute
# `pkg_resources.working_set` (accessed as a value, not one of the rewritable
# members) -- this forces the whole file to Tier 2.
TIER2_SRC = (
    "import pkg_resources\n"
    "\n"
    "def active():\n"
    "    return [d.project_name for d in pkg_resources.working_set]\n"
)


# --- append to an existing install_requires list, each metadata format (Req 4.1) -

def test_tier2_appends_pin_to_setup_py_list_preserving_entries(tmp_path):
    # Req 4.1, 4.4, 8.2: a non-Tier-1 use makes no source rewrite; `setuptools<82`
    # is appended to the existing `install_requires` list literal in setup.py,
    # with the pre-existing `click` entry preserved and every other line intact.
    # Only setup.py is reported changed -- not the source file.
    owner = "src/pkg/core.py"
    setup_py = (
        "from setuptools import setup\n"
        "\n"
        "setup(\n"
        '    name="pkg",\n'
        '    install_requires=["click"],\n'
        ")\n"
    )
    src_dir = tree(tmp_path, {owner: TIER2_SRC, "setup.py": setup_py})

    changed = R011.apply(
        src_dir, ctx={"owner_file": owner, "first_error": PKG_ERR}
    )

    # No source rewrite: the owner is byte-for-byte unchanged and still uses
    # pkg_resources. Only the metadata file is reported changed.
    assert changed == ["setup.py"]
    assert src_dir.read(owner) == TIER2_SRC
    assert "pkg_resources" in src_dir.read(owner)

    # setup.py gained the pin appended to the existing list, click preserved.
    assert src_dir.read("setup.py") == (
        "from setuptools import setup\n"
        "\n"
        "setup(\n"
        '    name="pkg",\n'
        '    install_requires=["click", "setuptools<82"],\n'
        ")\n"
    )


def test_tier2_appends_pin_to_setup_cfg_block_preserving_entries(tmp_path):
    # Req 4.1, 4.4, 8.2: for a setup.cfg `install_requires =` block, the pin is
    # appended as a new indented continuation line after the last existing entry,
    # which is preserved. The source file is unchanged; only setup.cfg is changed.
    owner = "src/pkg/core.py"
    setup_cfg = (
        "[options]\n"
        "install_requires =\n"
        "    click\n"
    )
    src_dir = tree(tmp_path, {owner: TIER2_SRC, "setup.cfg": setup_cfg})

    changed = R011.apply(
        src_dir, ctx={"owner_file": owner, "first_error": PKG_ERR}
    )

    assert changed == ["setup.cfg"]
    assert src_dir.read(owner) == TIER2_SRC
    assert "pkg_resources" in src_dir.read(owner)

    # setup.cfg gained the pin as a new indented continuation line, click kept.
    assert src_dir.read("setup.cfg") == (
        "[options]\n"
        "install_requires =\n"
        "    click\n"
        "    setuptools<82\n"
    )


def test_tier2_appends_pin_to_pyproject_array_preserving_entries(tmp_path):
    # Req 4.1, 4.4, 8.2: for a PEP 621 pyproject.toml `[project]` dependencies
    # array, the pin is appended to the array, the pre-existing `click` entry
    # preserved. The source file is unchanged; only pyproject.toml is changed.
    owner = "src/pkg/core.py"
    pyproject = (
        "[project]\n"
        'name = "pkg"\n'
        'dependencies = ["click"]\n'
    )
    src_dir = tree(tmp_path, {owner: TIER2_SRC, "pyproject.toml": pyproject})

    changed = R011.apply(
        src_dir, ctx={"owner_file": owner, "first_error": PKG_ERR}
    )

    assert changed == ["pyproject.toml"]
    assert src_dir.read(owner) == TIER2_SRC
    assert "pkg_resources" in src_dir.read(owner)

    # pyproject.toml gained the pin appended to the array, click preserved.
    assert src_dir.read("pyproject.toml") == (
        "[project]\n"
        'name = "pkg"\n'
        'dependencies = ["click", "setuptools<82"]\n'
    )


# --- insert install_requires into a setup(...) call that has none (Req 4.5) ---

def test_tier2_inserts_install_requires_into_setup_call_with_none(tmp_path):
    # Req 4.5, 8.2: when setup.py calls setup(...) with NO install_requires
    # keyword argument, r011 inserts `install_requires=["setuptools<82"]` into the
    # call, leaving every other argument (name, version) and line intact. The
    # source file is unchanged; only setup.py is reported changed.
    owner = "src/pkg/core.py"
    setup_py = (
        "from setuptools import setup\n"
        "\n"
        "setup(\n"
        '    name="pkg",\n'
        '    version="1.0",\n'
        ")\n"
    )
    src_dir = tree(tmp_path, {owner: TIER2_SRC, "setup.py": setup_py})

    changed = R011.apply(
        src_dir, ctx={"owner_file": owner, "first_error": PKG_ERR}
    )

    assert changed == ["setup.py"]
    assert src_dir.read(owner) == TIER2_SRC
    assert "pkg_resources" in src_dir.read(owner)

    # setup.py now declares install_requires=["setuptools<82"]; the pre-existing
    # name and version arguments are intact.
    new_setup = src_dir.read("setup.py")
    assert 'install_requires=["setuptools<82"]' in new_setup
    assert 'name="pkg"' in new_setup
    assert 'version="1.0"' in new_setup


# --- an existing setuptools entry is never duplicated or tightened (Req 4.2) --

def test_tier2_existing_setuptools_entry_leaves_file_unchanged(tmp_path):
    # Req 4.2: when `setuptools` is already declared (here with a different
    # specifier, `setuptools>=40`), the Tier-2 pin is a no-op: the entry is NOT
    # duplicated and NOT tightened to `<82`, setup.py is left byte-for-byte
    # unchanged, and nothing is reported changed. The source file is also
    # unchanged. Using a RecordingSourceTree makes the absence of any write
    # observable.
    owner = "src/pkg/core.py"
    setup_py = (
        "from setuptools import setup\n"
        "\n"
        "setup(\n"
        '    name="pkg",\n'
        '    install_requires=["setuptools>=40", "click"],\n'
        ")\n"
    )
    src_dir = recording_tree(tmp_path, {owner: TIER2_SRC, "setup.py": setup_py})

    changed = R011.apply(
        src_dir, ctx={"owner_file": owner, "first_error": PKG_ERR}
    )

    # Already declared by name -> no change, no write, nothing reported.
    assert changed == []
    assert src_dir.writes == []
    # setup.py is byte-for-byte unchanged: the existing specifier is not
    # tightened and setuptools is not duplicated.
    assert src_dir.read("setup.py") == setup_py
    # The install_requires list still holds exactly the one setuptools entry
    # (the original `setuptools>=40`), never a second appended one.
    assert src_dir.read("setup.py").count('"setuptools') == 1
    assert "setuptools<82" not in src_dir.read("setup.py")
    # The source file is unchanged as well.
    assert src_dir.read(owner) == TIER2_SRC


# --- exactly one tier per file: a mixed file goes entirely to Tier 2 (Req 8.3) -

def test_mixed_tier1_and_non_tier1_members_go_entirely_to_tier2(tmp_path):
    # Req 8.3: a file that uses BOTH a Tier-1 member
    # (`get_distribution(X).version`, normally rewritten) AND a non-Tier-1 member
    # (`pkg_resources.working_set`) is NOT split across tiers. Because one member
    # is outside the Tier_1_Rewrite_Set, the WHOLE file falls to Tier 2: no source
    # rewrite happens (the Tier-1 member is left in place, pkg_resources still
    # imported and used) and the pin is added to build metadata instead. This
    # proves exactly one tier applied -- Tier 2 -- never both.
    owner = "src/pkg/core.py"
    src = (
        "import pkg_resources\n"
        "\n"
        '__version__ = pkg_resources.get_distribution("pkg").version\n'
        "\n"
        "def active():\n"
        "    return [d.project_name for d in pkg_resources.working_set]\n"
    )
    setup_py = (
        "from setuptools import setup\n"
        "\n"
        "setup(\n"
        '    name="pkg",\n'
        '    install_requires=["click"],\n'
        ")\n"
    )
    src_dir = tree(tmp_path, {owner: src, "setup.py": setup_py})

    changed = R011.apply(
        src_dir, ctx={"owner_file": owner, "first_error": PKG_ERR}
    )

    # Tier 2 applied, not Tier 1: the source file is byte-for-byte unchanged, the
    # Tier-1 member was NOT rewritten (no importlib.metadata rewrite), and
    # pkg_resources is still imported and used. Only setup.py changed.
    assert changed == ["setup.py"]
    assert src_dir.read(owner) == src
    assert "pkg_resources.get_distribution" in src_dir.read(owner)
    assert "pkg_resources.working_set" in src_dir.read(owner)
    assert "importlib.metadata" not in src_dir.read(owner)

    # The pin landed in build metadata: exactly one tier applied.
    assert src_dir.read("setup.py") == (
        "from setuptools import setup\n"
        "\n"
        "setup(\n"
        '    name="pkg",\n'
        '    install_requires=["click", "setuptools<82"],\n'
        ")\n"
    )

# --- task 13: the Refuse_Path, static safety, and never-touch-tests edges ----
#
# These tests exercise the outcomes where r011 declines to act (the Refuse_Path),
# the guarantee that classifying a package never runs its code (static safety),
# and the never-touch-tests policy edges. They reuse the `tree()` /
# `recording_tree()` harness and the apply/ctx pattern from the earlier tasks.
#
# The Refuse_Path is the structural no-change outcome: the rule makes no change,
# reports an EMPTY changed list, and leaves the tree byte-for-byte unchanged
# (Req 6.3, 6.4). It is taken whenever the rule cannot act unambiguously:
#   - the owning file cannot be classified -- it does not parse (Python-2-only
#     syntax, etc.), or it binds `pkg_resources` with no analyzable use (Req 6.1);
#   - a Tier-2 pin is required but there is no editable build metadata and no
#     `setup(...)` call to add one to (Req 6.2); or
#   - deciding where to add the pin would require evaluating package code -- a
#     dynamically computed `install_requires` the static readers decline to chase
#     (Req 7.2).
#
# Static safety (Req 7.1): apply classifies via `ast.parse` and static regex
# reads only; it never executes package code. The sentinel test makes that
# observable -- a setup.py whose module-level body would raise and write a marker
# file IF executed is read statically on the Tier-2 path, and neither the raise
# nor the marker fires.
#
# The never-touch-tests edges (Req 9.1, 9.2, 9.3): a tree whose only
# `pkg_resources` use is in a test file is left byte-for-byte unchanged; the
# guarded `SourceTree.write` refuses a direct write to a test path; and build
# metadata is treated as non-test build source and edited through that same
# guard.

from engine.guard import GuardViolation


# --- Refuse: an unparseable source file (Req 6.1, 6.3, 6.4) ------------------

def test_refuse_unparseable_source_file_leaves_tree_unchanged(tmp_path):
    # Req 6.1, 6.3, 6.4: the owning file uses Python-2-only syntax (a `print`
    # statement), so `ast.parse` cannot read it and the file is unclassifiable.
    # The rule takes the Refuse_Path: no source rewrite, no metadata written, an
    # empty changed list, and the file left byte-for-byte unchanged. A
    # RecordingSourceTree makes the absence of any write observable.
    owner = "src/pkg/legacy.py"
    src = (
        "import pkg_resources\n"
        "\n"
        'print "python 2 only"\n'  # Python-2 print statement -> SyntaxError on 3.13
        '__version__ = pkg_resources.get_distribution("pkg").version\n'
    )
    src_dir = recording_tree(tmp_path, {owner: src})

    changed = R011.apply(
        src_dir, ctx={"owner_file": owner, "first_error": PKG_ERR}
    )

    assert changed == []
    assert src_dir.writes == []
    assert src_dir.read(owner) == src


# --- Refuse: a bare, unused `import pkg_resources` (Req 6.1, 6.3, 6.4) --------

def test_refuse_bare_unused_pkg_resources_import(tmp_path):
    # Req 6.1, 6.3, 6.4: the file binds `pkg_resources` via a bare
    # `import pkg_resources` but records NO analyzable use of it -- an import
    # present but used in a way the analyzer cannot see. The rule refuses rather
    # than guess: no rewrite, no metadata, empty changed list, file unchanged.
    # (Even a setup.py is present to show the rule does NOT fall through to a
    # Tier-2 pin for an unclassifiable file -- Refuse is total.)
    owner = "src/pkg/core.py"
    src = (
        "import pkg_resources\n"
        "\n"
        "def work():\n"
        "    return 42\n"
    )
    setup_py = (
        "from setuptools import setup\n"
        "\n"
        "setup(\n"
        '    name="pkg",\n'
        '    install_requires=["click"],\n'
        ")\n"
    )
    src_dir = recording_tree(tmp_path, {owner: src, "setup.py": setup_py})

    changed = R011.apply(
        src_dir, ctx={"owner_file": owner, "first_error": PKG_ERR}
    )

    assert changed == []
    assert src_dir.writes == []
    assert src_dir.read(owner) == src
    # Refuse is total: the setup.py is NOT touched (no Tier-2 fall-through).
    assert src_dir.read("setup.py") == setup_py


# --- Refuse: a Tier-2 need with no editable metadata and no setup() call ------
#     (Req 6.2, 6.3, 6.4)

def test_refuse_tier2_need_with_no_metadata_creates_no_file(tmp_path):
    # Req 6.2, 6.3, 6.4: the owning file uses a NON-Tier-1 member
    # (`pkg_resources.working_set`, accessed as a value), so it needs a Tier-2
    # pin. But the package has NO editable build metadata (no setup.py, setup.cfg,
    # or pyproject.toml) and no `setup(...)` call to insert install_requires into,
    # so there is nowhere to add the pin. The rule refuses: no source rewrite, NO
    # metadata file created, empty changed list, tree byte-for-byte unchanged.
    owner = "mypkg/core.py"
    src_dir = recording_tree(tmp_path, {owner: TIER2_SRC})

    changed = R011.apply(
        src_dir, ctx={"owner_file": owner, "first_error": PKG_ERR}
    )

    assert changed == []
    assert src_dir.writes == []
    assert src_dir.read(owner) == TIER2_SRC
    # No metadata file was synthesized out of thin air.
    assert not src_dir.exists("setup.py")
    assert not src_dir.exists("setup.cfg")
    assert not src_dir.exists("pyproject.toml")


# --- Refuse: a dynamically computed install_requires (code-dependent metadata)
#     (Req 7.1, 7.2, 6.3, 6.4)

def test_refuse_dynamically_computed_install_requires(tmp_path):
    # Req 7.2 (and 7.1): the owning file needs a Tier-2 pin, and setup.py assigns
    # `install_requires` a COMPUTED value -- the result of a function call
    # (`get_deps()`) with no inline list literal, no bare variable to chase, and
    # no literal requirements filename statically visible. Deciding where to add
    # the pin would require EVALUATING that call (running package code), which the
    # static readers refuse to do. The rule takes the Refuse_Path: no source
    # rewrite, setup.py left byte-for-byte unchanged, empty changed list.
    owner = "src/pkg/core.py"
    setup_py = (
        "from setuptools import setup\n"
        "from _deps import get_deps\n"
        "\n"
        "setup(\n"
        '    name="pkg",\n'
        "    install_requires=get_deps(),\n"
        ")\n"
    )
    src_dir = recording_tree(tmp_path, {owner: TIER2_SRC, "setup.py": setup_py})

    changed = R011.apply(
        src_dir, ctx={"owner_file": owner, "first_error": PKG_ERR}
    )

    assert changed == []
    assert src_dir.writes == []
    assert src_dir.read(owner) == TIER2_SRC
    # setup.py is read statically and left untouched: the computed value is never
    # evaluated to learn what to change.
    assert src_dir.read("setup.py") == setup_py


# --- Static safety: a setup.py side-effect sentinel never fires (Req 7.1) -----

def test_tier2_setup_py_read_statically_without_firing_side_effect(tmp_path):
    # Req 7.1: the owning file needs a Tier-2 pin, so the rule reads setup.py to
    # decide where the pin goes. This setup.py carries a module-level IMPORT-TIME
    # SIDE-EFFECT SENTINEL: if setup.py were ever executed, the module body would
    # write a marker file AND raise RuntimeError. Because r011 reads setup.py
    # purely statically (`ast.parse` / regex, never exec), the sentinel must NOT
    # fire: apply completes normally (no exception propagates), the marker file is
    # absent, and the Tier-2 pin is still appended to the install_requires list
    # literal -- proving the metadata was analyzed statically, not run.
    owner = "src/pkg/core.py"
    marker = tmp_path / "SENTINEL_FIRED"
    # A module-level statement that, IF EXECUTED, writes the marker and raises.
    # It sits before setup(...) so any execution of setup.py triggers it.
    setup_py = (
        "import pathlib\n"
        "from setuptools import setup\n"
        "\n"
        f"pathlib.Path({str(marker)!r}).write_text('fired', encoding='utf-8')\n"
        'raise RuntimeError("setup.py was executed -- static-read guarantee broken")\n'
        "\n"
        "setup(\n"
        '    name="pkg",\n'
        '    install_requires=["click"],\n'
        ")\n"
    )
    src_dir = tree(tmp_path, {owner: TIER2_SRC, "setup.py": setup_py})

    # apply must not raise: the sentinel raise only fires on execution, and r011
    # never executes setup.py.
    changed = R011.apply(
        src_dir, ctx={"owner_file": owner, "first_error": PKG_ERR}
    )

    # The side effect never happened: no marker file, no exception.
    assert not marker.exists()

    # The static read still succeeded and the Tier-2 pin was appended to the
    # existing install_requires list; the sentinel lines are preserved verbatim.
    assert changed == ["setup.py"]
    assert src_dir.read(owner) == TIER2_SRC
    assert 'install_requires=["click", "setuptools<82"]' in src_dir.read("setup.py")
    # The sentinel statements are still present, byte-for-byte, never executed.
    assert "raise RuntimeError" in src_dir.read("setup.py")


# --- Never-touch-tests: only use is in a test file -> tree unchanged ----------
#     (Req 9.1, 9.2)

def test_test_only_pkg_resources_use_leaves_tree_unchanged(tmp_path):
    # Req 9.1, 9.2: the ONLY `pkg_resources` use in the whole tree lives in a test
    # file, and the error's owner is that test file. apply() mirrors the matcher's
    # gate as a structural backstop: a test-path owner is out of r011's
    # source-rewrite scope, so it makes no change, writes nothing, reports an empty
    # changed list, and leaves the test file (and the tree) byte-for-byte
    # unchanged. A RecordingSourceTree makes the absence of any write observable.
    test_owner = "tests/test_plugins.py"
    test_src = (
        "import pkg_resources\n"
        "\n"
        "def test_version():\n"
        '    assert pkg_resources.get_distribution("pkg").version\n'
    )
    src_dir = recording_tree(tmp_path, {test_owner: test_src})

    changed = R011.apply(
        src_dir, ctx={"owner_file": test_owner, "first_error": PKG_ERR}
    )

    assert changed == []
    assert src_dir.writes == []
    assert src_dir.read(test_owner) == test_src


# --- Never-touch-tests: a direct write to a test path raises the guard --------
#     (Req 9.1)

def test_direct_write_to_test_path_raises_guard_violation(tmp_path):
    # Req 9.1: the never-touch-tests policy is enforced structurally by the guard,
    # not only by r011's matcher/apply gating. A direct `SourceTree.write` to a
    # test path raises GuardViolation regardless of the caller -- this is the
    # single write channel every tier uses, so no rule can ever edit a test file.
    # A pre-existing test file is present; attempting to overwrite it must raise
    # and leave it byte-for-byte unchanged.
    test_path = "tests/test_x.py"
    original = "def test_x():\n    assert True\n"
    src_dir = tree(tmp_path, {test_path: original})

    import pytest

    with pytest.raises(GuardViolation):
        src_dir.write(test_path, "def test_x():\n    assert False\n")

    # The guard refused before writing: the test file is byte-for-byte unchanged.
    assert src_dir.read(test_path) == original


# --- Never-touch-tests: build metadata is non-test build source, edited via guard
#     (Req 9.3)

def test_build_metadata_edited_through_the_guard_as_non_test_source(tmp_path):
    # Req 9.3: a Tier-2 pin targets build metadata (setup.py here). Build metadata
    # is NOT a test file, so the guard treats it as ordinary build source and the
    # edit goes through the same guarded `SourceTree.write` channel. A
    # RecordingSourceTree shows the write happened, that it targeted the metadata
    # file (never a test path), and that `src_dir.is_test("setup.py")` is false --
    # i.e. metadata is non-test build source edited through the guard, not skipped.
    owner = "src/pkg/core.py"
    setup_py = (
        "from setuptools import setup\n"
        "\n"
        "setup(\n"
        '    name="pkg",\n'
        '    install_requires=["click"],\n'
        ")\n"
    )
    src_dir = recording_tree(tmp_path, {owner: TIER2_SRC, "setup.py": setup_py})

    changed = R011.apply(
        src_dir, ctx={"owner_file": owner, "first_error": PKG_ERR}
    )

    # The pin was written through the guarded channel to the metadata file.
    assert changed == ["setup.py"]
    assert src_dir.writes == ["setup.py"]
    # setup.py is treated as non-test build source by the guard.
    assert src_dir.is_test("setup.py") is False
    # No test path was ever written, and the source file was not rewritten.
    assert all(not src_dir.is_test(rel) for rel in src_dir.writes)
    assert src_dir.read(owner) == TIER2_SRC
    assert src_dir.read("setup.py") == (
        "from setuptools import setup\n"
        "\n"
        "setup(\n"
        '    name="pkg",\n'
        '    install_requires=["click", "setuptools<82"],\n'
        ")\n"
    )

# --- task 15.1: Property 1 -- matcher claims a source-owned pkg_resources error
#
# The example tests above pin specific error/owner pairs; this Hypothesis
# property generalizes the claim across the whole input space the matcher is
# meant to accept: ANY `No module named 'pkg_resources...'` error (with or
# without a submodule tail, under any of the failure prefixes the engine sees)
# paired with ANY package-SOURCE (non-test) owner path. The matcher is a pure
# text/path decision -- no file I/O, no code execution -- so the property drives
# `R011.matches(error_text, owner_file)` directly over generated inputs.
#
# Non-test owners are generated from a safe path alphabet and then filtered
# through the engine's own `is_test_path` with `assume(...)`, so the generator
# can never smuggle a test-path shape (tests/, test/, test_*.py, *_test.py,
# conftest.py) past the property and no example asserts the wrong thing.

import tempfile
from pathlib import Path as _Path

from hypothesis import assume, given, settings
from hypothesis import strategies as st

from engine.guard import is_test_path

# Identifier-ish path segments: a leading letter then letters/digits/underscore,
# kept short. These never start with "test_" or end with "_test" by shape, but
# the `assume(not is_test_path(...))` guard below is the real guarantee.
_SEG = st.from_regex(r"[a-z][a-z0-9_]{0,7}", fullmatch=True)

# A source (non-test) relpath: one or more segments joined by "/", with a ".py"
# leaf. Filtered through is_test_path so only genuine source owners survive.
_SOURCE_OWNER = st.lists(_SEG, min_size=1, max_size=4).map(
    lambda parts: "/".join(parts) + ".py"
)

# The failure prefixes the engine observes in front of the quoted module name.
_ERR_PREFIX = st.sampled_from(
    ["ModuleNotFoundError: ", "ImportError: ", ""]
)

# Submodule tails appended to the top-level `pkg_resources` module name: the
# empty tail is the top-level form `pkg_resources`; the others are submodule
# forms like `pkg_resources.extern` that must reduce to the top level.
_SUBMODULE_TAIL = st.one_of(
    st.just(""),
    st.lists(_SEG, min_size=1, max_size=3).map(lambda p: "." + ".".join(p)),
)


# Feature: r011-pkg-resources, Property 1: Matcher claims a source-owned pkg_resources error
# Validates: Requirements 1.1, 1.4, 5.2
@settings(max_examples=200, deadline=None)
@given(prefix=_ERR_PREFIX, tail=_SUBMODULE_TAIL, owner=_SOURCE_OWNER)
def test_matcher_claims_source_owned_pkg_resources_error(prefix, tail, owner):
    """Feature: r011-pkg-resources, Property 1: Matcher claims a source-owned pkg_resources error.

    For any `No module named 'pkg_resources<tail>'` error -- bare top-level or
    any submodule form -- paired with any package-SOURCE (non-test) owner path,
    `R011.matches` returns true (Req 1.1, 5.2). The submodule form reduces to the
    top-level `pkg_resources` BEFORE the decision (Req 1.4): a submodule-tail
    error claims exactly when its top-level form does, so both forms yield the
    same (true) verdict for the same source owner.

    Validates: Requirements 1.1, 1.4, 5.2
    """
    # Only package-source owners belong to this property; the generator shape
    # avoids test paths, and this assume is the hard guarantee that no guarded
    # test-path shape slips through.
    assume(not is_test_path(owner))

    error_text = f"{prefix}No module named 'pkg_resources{tail}'"
    top_level_text = f"{prefix}No module named 'pkg_resources'"

    # Req 1.1, 5.2: the missing-pkg_resources error on a source owner is claimed.
    assert R011.matches(error_text, owner) is True

    # Req 1.4: the submodule form reduces to top-level `pkg_resources` before the
    # decision -- it claims exactly when the reduced top-level form does, so both
    # verdicts agree (and are true) for the same source owner.
    assert R011.matches(error_text, owner) is R011.matches(top_level_text, owner)
    assert R011.matches(top_level_text, owner) is True

# --- task 15.2: Property 2 -- matcher declines a test-owned pkg_resources error
#
# The mirror of Property 1: for the SAME space of `No module named
# 'pkg_resources...'` errors, pairing the error with a TEST-file owner must make
# the matcher decline (return false), because r011 only claims the error for
# package-source owners and leaves a test-file pkg_resources import unedited
# (Req 1.2, 5.3). This is the file-aware gate that keeps the never-touch-tests
# policy from ever selecting r011 for a test file.
#
# The owner generator below constructs a path of each guarded test-path shape --
# a `tests/`- or `test/`-dir prefix, a `test_*.py` leaf, a `*_test.py` leaf, and
# a `conftest.py` leaf -- optionally under leading package directories, so every
# shape the guard protects is exercised. `assume(is_test_path(owner))` is the
# hard guarantee that only genuine test paths reach the assertion, so no example
# can smuggle a source path past the property. The error-text generators
# (`_ERR_PREFIX`, `_SUBMODULE_TAIL`) are reused from task 15.1.

# Leading (non-test) package directories a test path may sit under, e.g.
# `src/pkg/tests/...`. Kept short; each segment is a plain identifier.
_LEAD_DIRS = st.lists(_SEG, min_size=0, max_size=3).map(
    lambda parts: ("/".join(parts) + "/") if parts else ""
)

# A test-directory segment (`tests` or `test`) followed by a `.py` leaf of any
# shape -> the "under a tests/ or test/ directory" guarded shape.
_TEST_DIR_OWNER = st.builds(
    lambda lead, testdir, leaf: f"{lead}{testdir}/{leaf}.py",
    _LEAD_DIRS,
    st.sampled_from(["tests", "test"]),
    _SEG,
)

# A `test_*.py` leaf (optionally under leading package dirs) -> the "test_ prefix"
# guarded shape.
_TEST_PREFIX_OWNER = st.builds(
    lambda lead, name: f"{lead}test_{name}.py",
    _LEAD_DIRS,
    _SEG,
)

# A `*_test.py` leaf (optionally under leading package dirs) -> the "_test suffix"
# guarded shape.
_TEST_SUFFIX_OWNER = st.builds(
    lambda lead, name: f"{lead}{name}_test.py",
    _LEAD_DIRS,
    _SEG,
)

# A `conftest.py` leaf (optionally under leading package dirs) -> the
# "conftest.py" guarded shape.
_CONFTEST_OWNER = _LEAD_DIRS.map(lambda lead: f"{lead}conftest.py")

# Every guarded test-path shape, one strategy.
_TEST_OWNER = st.one_of(
    _TEST_DIR_OWNER,
    _TEST_PREFIX_OWNER,
    _TEST_SUFFIX_OWNER,
    _CONFTEST_OWNER,
)


# Feature: r011-pkg-resources, Property 2: Matcher declines a test-owned pkg_resources error
# Validates: Requirements 1.2, 5.3
@settings(max_examples=200, deadline=None)
@given(prefix=_ERR_PREFIX, tail=_SUBMODULE_TAIL, owner=_TEST_OWNER)
def test_matcher_declines_test_owned_pkg_resources_error(prefix, tail, owner):
    """Feature: r011-pkg-resources, Property 2: Matcher declines a test-owned pkg_resources error.

    For any `No module named 'pkg_resources<tail>'` error -- bare top-level or
    any submodule form -- paired with a TEST-file owner of any guarded shape
    (`tests/`, `test/`, `test_*.py`, `*_test.py`, `conftest.py`, optionally under
    leading package directories), `R011.matches` returns false: the error would
    be claimed for a source owner, but a test-file owner leaves the pkg_resources
    import unedited (Req 1.2, 5.3). The submodule and top-level forms agree,
    because the owner gate (not the error text) is what declines here.

    Validates: Requirements 1.2, 5.3
    """
    # Only genuine test paths belong to this property; this assume is the hard
    # guarantee that every generated owner is one of the guarded test-path shapes.
    assume(is_test_path(owner))

    error_text = f"{prefix}No module named 'pkg_resources{tail}'"
    top_level_text = f"{prefix}No module named 'pkg_resources'"

    # Req 1.2, 5.3: a pkg_resources error on a test-file owner is declined, so the
    # test file's import is left unedited and r011 is never selected for it.
    assert R011.matches(error_text, owner) is False

    # The decline is driven by the owner gate, not the error text: the submodule
    # and reduced top-level forms yield the same (false) verdict for a test owner.
    assert R011.matches(error_text, owner) is R011.matches(top_level_text, owner)
    assert R011.matches(top_level_text, owner) is False

# --- task 15.3: Property 3 -- matcher declines an unrelated error
#
# The complement of Properties 1 and 2: whatever the owner, an error that is NOT
# a missing-`pkg_resources` error must be declined. Properties 1/2 fix the error
# text to the `pkg_resources` family and vary the owner's test/non-test status;
# this property fixes nothing about the owner and instead varies the error text
# across everything OUTSIDE that family -- a different quoted top-level module
# (`No module named 'numpy'`, arbitrary identifiers) and non-module failures
# (`invalid mode: 'U'`, a SyntaxError line, arbitrary free text). For every such
# error, paired with an owner of ANY shape (package source, any guarded test
# shape, or an unknown owner / None), `R011.matches` returns false (Req 1.3): the
# decline is driven by the error text not matching the `pkg_resources` family, so
# it holds regardless of who owns the failing file.
#
# The "other module" generator is the delicate part: it must never produce a
# top-level `pkg_resources` error, because that WOULD be claimed (for a source
# owner) and is the subject of Property 1, not this one. The module name is drawn
# from dotted identifier paths and then filtered with `assume(...)` so it is
# never exactly `pkg_resources` and never has `pkg_resources` as its top-level
# segment (`pkg_resources.<...>`); both forms reduce to top-level `pkg_resources`
# and are excluded here.

# A dotted module path (`a`, `a.b`, `numpy`, `click.core`, ...) built from the
# shared identifier segment strategy. Used as the quoted name in a
# `No module named '<name>'` error for a module that is NOT pkg_resources.
_OTHER_MODULE = st.lists(_SEG, min_size=1, max_size=3).map(".".join)

# Non-module failure shapes r011 must also decline: the open 'U'-mode error, a
# representative SyntaxError line, and arbitrary free text that mentions neither
# a module-not-found shape nor pkg_resources.
_NON_MODULE_ERR = st.one_of(
    st.just("ValueError: invalid mode: 'U'"),
    st.just("SyntaxError: invalid syntax"),
    st.text(
        alphabet=st.characters(
            whitelist_categories=("L", "N", "P", "Zs"),
        ),
        max_size=60,
    ),
)

# An owner of ANY shape: a package-source path, any guarded test-path shape, or
# an unknown owner (None). The property must hold for every one of these.
_ANY_OWNER = st.one_of(_SOURCE_OWNER, _TEST_OWNER, st.none())


# Feature: r011-pkg-resources, Property 3: Matcher declines an unrelated error
# Validates: Requirements 1.3
@settings(max_examples=200, deadline=None)
@given(
    other_module=_OTHER_MODULE,
    non_module_err=_NON_MODULE_ERR,
    prefix=_ERR_PREFIX,
    owner=_ANY_OWNER,
)
def test_matcher_declines_unrelated_error(
    other_module, non_module_err, prefix, owner
):
    """Feature: r011-pkg-resources, Property 3: Matcher declines an unrelated error.

    For any error that is NOT a missing-`pkg_resources` error -- a
    `No module named '<other>'` whose quoted top-level module is not
    `pkg_resources`, or a non-module failure such as `invalid mode: 'U'`, a
    SyntaxError line, or arbitrary free text -- paired with an owner of ANY shape
    (package source, any guarded test shape, or an unknown owner / None),
    `R011.matches` returns false (Req 1.3). The decline is driven by the error
    text falling outside the `pkg_resources` family, so it holds for every owner.

    Validates: Requirements 1.3
    """
    # The "other module" must never reduce to top-level `pkg_resources`: exclude
    # the exact name and any `pkg_resources.<...>` submodule form (both of which
    # ARE claimed for a source owner -- that is Property 1, not this one).
    assume(other_module != "pkg_resources")
    assume(not other_module.startswith("pkg_resources."))
    # A free-text non-module error must also never accidentally spell a
    # pkg_resources import failure.
    assume("pkg_resources" not in non_module_err)

    other_module_err = f"{prefix}No module named '{other_module}'"

    # Req 1.3: a different quoted top-level module is not a pkg_resources error,
    # so the matcher declines regardless of owner.
    assert R011.matches(other_module_err, owner) is False

    # Req 1.3: a non-module failure shape is likewise never claimed, for any owner.
    assert R011.matches(non_module_err, owner) is False

# --- task 15.4: Property 4 -- a Tier-1 rewrite leaves no pkg_resources reference
#
# The example tests in task 11 pin specific Tier-1 inputs to exact rewritten
# output; this Hypothesis property generalizes the END-STATE guarantee across the
# whole space of Tier-1 files: whatever Tier-1 members a file uses, through
# whichever import form, wrapped in whatever unrelated surrounding lines, after
# `apply` NO `pkg_resources` reference survives -- no `import pkg_resources`, no
# `from pkg_resources import ...`, and no `pkg_resources.<member>` call. Every
# use was rewritten to a stdlib equivalent and the now-dead import was removed
# (Req 2.1).
#
# The generator below composes a Tier-1 source file from the Tier-1 member set
# and is written as a REUSABLE strategy (`_tier1_source_file`) that tasks 15.5
# (imports added) and 15.6 (byte preservation) reuse: it returns the file text
# together with the set of members it used and which stdlib imports those
# rewrites require, which those later properties read. By construction EVERY
# `pkg_resources` use it emits is Tier-1 (drawn only from the canonical shapes
# the rule maps), so the file classifies Tier 1 and `apply` rewrites it -- which
# the property confirms by asserting `apply` reported the owner changed.
#
# `resource_filename` is deliberately NOT in the generated member set: a
# lifetime-sensitive `resource_filename` use falls to Tier 2 per the
# implementation, so including it could produce a non-Tier-1 file. The six
# members below are exactly the ones the rule maps to an identical stdlib result.

# Canonical argument literals the rewrites accept: string literals for
# distribution names, entry-point groups/names, package names, and resource
# names. Kept to a safe, quote-free alphabet so each generated call is
# syntactically valid and its `ast` span is unambiguous.
_PKG_LITERAL = st.from_regex(r"[a-z][a-z0-9_.\-]{0,15}", fullmatch=True)
_RESOURCE_NAME = st.from_regex(r"[a-z][a-z0-9_./\-]{0,20}", fullmatch=True)

# Unrelated lines woven between the pkg_resources uses: blank lines, comments,
# unrelated imports, and simple assignments. None mention pkg_resources, so they
# neither add a use nor a false positive to the "no reference remains" check.
# The assignment target is prefixed `unrelated_` so a filler line can never
# shadow the `pkg_resources` module alias or a direct-import binding (both drawn
# from the bare `_SEG` alphabet); a filler that rebound such a name would change
# how the file reaches `pkg_resources` and break the Tier-1 classification.
_UNRELATED_LINE = st.one_of(
    st.just(""),
    st.just("# an unrelated comment"),
    st.just("import os"),
    st.just("import sys"),
    st.just("from collections import OrderedDict"),
    st.builds(
        lambda n, v: f"unrelated_{n} = {v}",
        _SEG,
        st.integers(min_value=0, max_value=99),
    ),
)


def _tier1_use(member, args, *, qualified, alias, direct_binding):
    """Return the expression text for one Tier-1 `pkg_resources` use.

    `member` is the canonical member name and `args` its string-literal
    argument(s). `qualified` selects the import form: when true the use is
    written as `<alias>.<member>(...)` (qualified form, `alias` being the bound
    module name -- `pkg_resources` or an `as` alias); when false it is written as
    `<direct_binding>(...)` (direct form, `direct_binding` being the locally
    bound name from `from pkg_resources import member [as direct_binding]`). The
    `.version` tail for `get_distribution` is appended in either form so the
    whole `get_distribution(X).version` attribute access is the rewritten span.
    """
    callee = f"{alias}.{member}" if qualified else direct_binding
    call = f"{callee}({args})"
    if member == "get_distribution":
        return call + ".version"
    return call


def _tier1_call_members_for(member, draw):
    """Draw canonical argument text for `member` and return (args_text, is_resource).

    Produces exactly the call shapes the rule maps to an identical stdlib result:
    `get_distribution(X)` / single-literal `require(X)` take one dist literal;
    `iter_entry_points(group)` or `iter_entry_points(group, name)` take one or
    two literals; `resource_string`/`resource_stream` take a package literal and
    a resource-name literal. `is_resource` reports whether the rewrite needs
    `importlib.resources` (True) or `importlib.metadata` (False), which the
    reusable strategy accumulates for tasks 15.5/15.6.
    """
    if member in ("get_distribution", "require"):
        dist = draw(_PKG_LITERAL)
        return f'"{dist}"', False
    if member == "iter_entry_points":
        group = draw(_PKG_LITERAL)
        if draw(st.booleans()):
            name = draw(_PKG_LITERAL)
            return f'"{group}", "{name}"', False
        return f'"{group}"', False
    # resource_string / resource_stream
    pkg = draw(_PKG_LITERAL)
    name = draw(_RESOURCE_NAME)
    return f'"{pkg}", "{name}"', True


# The six Tier-1 members (resource_filename excluded -- it can fall to Tier 2).
_TIER1_MEMBERS = (
    "get_distribution",
    "require",
    "iter_entry_points",
    "resource_string",
    "resource_stream",
)


@st.composite
def _tier1_source_file(draw):
    """Compose a Tier-1 `pkg_resources` source file (reusable across 15.4-15.6).

    Returns a dict with:
      - ``text``: the full source file, every `pkg_resources` use Tier-1, wrapped
        in arbitrary unrelated lines (blank lines, comments, unrelated imports,
        assignments);
      - ``members``: the set of canonical Tier-1 members the file uses;
      - ``needs_metadata`` / ``needs_resources``: whether a metadata / resource
        rewrite fires (so task 15.5 can assert exactly those stdlib imports are
        added);
      - ``qualified``: the import form used (True = qualified
        `import pkg_resources`, False = direct `from pkg_resources import ...`).

    By construction the file classifies Tier 1: every emitted use is drawn from
    `_TIER1_MEMBERS` in a canonical shape the rule maps, so `apply` rewrites it.
    To keep the import block unambiguous a single import form is used per file
    (all qualified or all direct); tasks 15.4-15.6 each cover both forms because
    the strategy draws the form per example.
    """
    qualified = draw(st.booleans())
    # For the qualified form, optionally bind an `as` alias; the direct form
    # imports each used member (optionally with an `as` binding). Aliases and
    # bindings are prefixed `pr_` / `m_` so they can never collide with a filler
    # line's `import os` / `import sys` / `from collections import OrderedDict`
    # or its `unrelated_*` assignment -- the generated file reaches
    # `pkg_resources` only through these names.
    use_alias = qualified and draw(st.booleans())
    alias = ("pr_" + draw(_SEG)) if use_alias else "pkg_resources"

    # Draw 1-4 Tier-1 uses.
    n_uses = draw(st.integers(min_value=1, max_value=4))
    members = [draw(st.sampled_from(_TIER1_MEMBERS)) for _ in range(n_uses)]

    # For the direct form, each distinct member needs a local binding; optionally
    # alias it. Build a stable binding map so the import line and the call sites
    # agree.
    direct_bindings: dict[str, str] = {}
    if not qualified:
        for m in members:
            if m in direct_bindings:
                continue
            if draw(st.booleans()):
                # Suffix with the member's position in the binding map so two
                # distinct members never draw the same `as` binding (which would
                # be a duplicate import name, not a valid Tier-1 file).
                direct_bindings[m] = f"m_{draw(_SEG)}_{len(direct_bindings)}"
            else:
                direct_bindings[m] = m

    # Build each use's statement, binding its result to a fresh-ish variable so
    # the expression sits in a normal statement context.
    use_statements: list[str] = []
    needs_metadata = False
    needs_resources = False
    for i, m in enumerate(members):
        args, is_resource = _tier1_call_members_for(m, draw)
        needs_resources = needs_resources or is_resource
        needs_metadata = needs_metadata or (not is_resource)
        expr = _tier1_use(
            m, args,
            qualified=qualified, alias=alias,
            direct_binding=direct_bindings.get(m, m),
        )
        use_statements.append(f"_v{i} = {expr}")

    # The import line(s): a single qualified import, or a single direct import of
    # every used member (deduped, in a stable order) with any `as` bindings.
    if qualified:
        import_line = (
            f"import pkg_resources as {alias}" if use_alias else "import pkg_resources"
        )
    else:
        parts = []
        for m in dict.fromkeys(members):  # dedupe, preserve order
            binding = direct_bindings[m]
            parts.append(m if binding == m else f"{m} as {binding}")
        import_line = "from pkg_resources import " + ", ".join(parts)

    # Weave arbitrary unrelated lines before the import, between uses, and after.
    # `fillers` accumulates every unrelated line emitted (in order), so task 15.6
    # can assert each one survives `apply` byte-for-byte; this is an ADDITIVE
    # return key -- tasks 15.4/15.5 read only the keys they already used.
    fillers: list[str] = []

    def _filler():
        k = draw(st.integers(min_value=0, max_value=2))
        produced = [draw(_UNRELATED_LINE) for _ in range(k)]
        fillers.extend(produced)
        return produced

    lines: list[str] = []
    lines += _filler()
    lines.append(import_line)
    lines += _filler()
    for stmt in use_statements:
        lines.append(stmt)
        lines += _filler()

    text = "\n".join(lines) + "\n"
    return {
        "text": text,
        "members": set(members),
        "needs_metadata": needs_metadata,
        "needs_resources": needs_resources,
        "qualified": qualified,
        "fillers": fillers,
    }


# Feature: r011-pkg-resources, Property 4: A Tier-1 rewrite leaves no pkg_resources reference behind
# Validates: Requirements 2.1
@settings(max_examples=200, deadline=None)
@given(spec=_tier1_source_file())
def test_tier1_rewrite_leaves_no_pkg_resources_reference(spec):
    """Feature: r011-pkg-resources, Property 4: A Tier-1 rewrite leaves no pkg_resources reference behind.

    For any source file whose every `pkg_resources` use is Tier-1 -- drawn from
    the canonical rewritable shapes, through the qualified or direct import form,
    wrapped in arbitrary unrelated lines -- `apply` rewrites the file and NO
    `pkg_resources` reference survives: no `import pkg_resources`, no
    `from pkg_resources import ...`, and no `pkg_resources.<member>` call. Every
    use was mapped to a stdlib equivalent and the dead import removed (Req 2.1).

    Validates: Requirements 2.1
    """
    owner = "src/pkg/core.py"
    # A fresh work directory per generated example (the `tmp_path` fixture is not
    # reset between @given inputs, so build the SourceTree over a per-example
    # temporary directory instead).
    with tempfile.TemporaryDirectory() as tmp:
        src_dir = tree(_Path(tmp), {owner: spec["text"]})

        changed, new = _apply_and_read(src_dir, owner)

        # The file is Tier-1 by construction, so apply rewrote it and reported it.
        assert changed == [owner]

        # No pkg_resources reference of any form survives.
        assert "pkg_resources" not in new
        assert "import pkg_resources" not in new
        assert "from pkg_resources import" not in new

# --- task 15.5: Property 5 -- Tier 1 adds exactly the imports its rewrites require
#
# Property 4 (task 15.4) pins the end state that no `pkg_resources` reference
# survives a Tier-1 rewrite; this property pins the complementary guarantee about
# the stdlib imports the rewrite ADDS: exactly the ones its rewrites require, and
# no more. Reusing the `_tier1_source_file()` composite strategy from task 15.4,
# every generated file reports which rewrites fire (`needs_metadata` iff a
# metadata rewrite -- get_distribution/require/iter_entry_points -- fires,
# `needs_resources` iff a resource rewrite -- resource_string/resource_stream --
# fires), so the property can assert the precise iff relationship:
#
#   * `import importlib.metadata` appears IFF `needs_metadata`;
#   * `import importlib.resources` appears IFF `needs_resources`;
#   * no stdlib import that no rewrite uses is ever added -- a metadata-only file
#     never gains `importlib.resources`, and a resource-only file never gains
#     `importlib.metadata` (Req 2.1, 3.3).
#
# Idempotence: re-running `apply` on the already-rewritten result adds no further
# import. After the first pass no `pkg_resources` use remains, so the second-pass
# classify finds nothing to rewrite and the rule is a no-op -- the text is stable
# and the count of each stdlib import stays exactly 1 (no duplicate
# `import importlib.metadata` / `import importlib.resources`). The second pass is
# run over a FRESH tree built from the first pass's output, with the same ctx.


# Feature: r011-pkg-resources, Property 5: Tier 1 adds exactly the imports its rewrites require
# Validates: Requirements 2.1, 3.3
@settings(max_examples=200, deadline=None)
@given(spec=_tier1_source_file())
def test_tier1_adds_exactly_the_imports_its_rewrites_require(spec):
    """Feature: r011-pkg-resources, Property 5: Tier 1 adds exactly the imports its rewrites require.

    For any Tier-1 source file, after `apply` the rewritten text contains
    `import importlib.metadata` IFF a metadata rewrite fired (`needs_metadata`)
    and `import importlib.resources` IFF a resource rewrite fired
    (`needs_resources`); no stdlib import that no rewritten expression uses is
    ever added (a metadata-only file never gains `importlib.resources`, and a
    resource-only file never gains `importlib.metadata`). Re-running `apply` on
    the already-rewritten result adds no further import: with no `pkg_resources`
    use left the second pass is a no-op, so the text is stable and each stdlib
    import still appears exactly once -- no duplicate is introduced (Req 2.1, 3.3).

    Validates: Requirements 2.1, 3.3
    """
    owner = "src/pkg/core.py"
    # A fresh work directory per generated example (the `tmp_path` fixture is not
    # reset between @given inputs, so build the SourceTree over a per-example
    # temporary directory instead).
    with tempfile.TemporaryDirectory() as tmp:
        src_dir = tree(_Path(tmp), {owner: spec["text"]})

        changed, new = _apply_and_read(src_dir, owner)

        # The file is Tier-1 by construction, so apply rewrote it and reported it.
        assert changed == [owner]

        # Exactly the imports the rewrites require: metadata iff a metadata
        # rewrite fired, resources iff a resource rewrite fired.
        assert ("import importlib.metadata" in new) is spec["needs_metadata"]
        assert ("import importlib.resources" in new) is spec["needs_resources"]

        # No stdlib import that no rewrite uses is ever added: a file that needs
        # only one of the two stdlib modules never gains the other.
        if not spec["needs_metadata"]:
            assert "importlib.metadata" not in new
        if not spec["needs_resources"]:
            assert "importlib.resources" not in new

        # Count each added stdlib import at most once after the first pass (the
        # rewrite inserts idempotently).
        metadata_count_1 = new.count("import importlib.metadata")
        resources_count_1 = new.count("import importlib.resources")
        assert metadata_count_1 == (1 if spec["needs_metadata"] else 0)
        assert resources_count_1 == (1 if spec["needs_resources"] else 0)

    # Idempotence: a SECOND pass over the already-rewritten text adds no further
    # import. Build a fresh tree from the first pass's output and apply again with
    # the same ctx. No `pkg_resources` use remains, so the rule is a no-op: the
    # text is unchanged and each stdlib import count is unchanged (no duplicate
    # `import importlib.metadata` / `import importlib.resources` appears).
    with tempfile.TemporaryDirectory() as tmp2:
        src_dir2 = tree(_Path(tmp2), {owner: new})

        changed2, new2 = _apply_and_read(src_dir2, owner)

        # The already-rewritten file has no pkg_resources use to rewrite, so the
        # second pass reports nothing changed and leaves the text byte-for-byte
        # stable.
        assert changed2 == []
        assert new2 == new

        # No further import was added: each stdlib import count is unchanged from
        # the first pass -- no duplicate import appeared on the second pass.
        assert new2.count("import importlib.metadata") == metadata_count_1
        assert new2.count("import importlib.resources") == resources_count_1

# --- task 15.6: Property 6 -- Tier 1 preserves every byte outside the edited spans
#
# Properties 4 and 5 pin what a Tier-1 rewrite DOES (no pkg_resources reference
# survives; exactly the required stdlib imports are added); this property pins
# what it must NOT touch: every byte OUTSIDE the rewritten `pkg_resources`
# expressions and the edited import lines is identical before and after `apply`
# (Req 3.1, 8.1). The rewrite is span-local -- it edits only the `ast`-reported
# spans of the `pkg_resources` uses and the import block -- so the unrelated
# surrounding lines must come through untouched.
#
# Reusing the `_tier1_source_file()` composite strategy from task 15.4 (now also
# returning the `fillers` list it wove between the import and the uses), the
# generated file is a sequence of distinct line categories: the pkg_resources
# import line, the `pkg_resources` use statements, and "unrelated filler" lines
# (blank lines, comments, unrelated imports, and `unrelated_* = <int>`
# assignments). None of the filler lines mention `pkg_resources`, so a Tier-1
# rewrite -- which edits only the pkg_resources spans and the import block -- must
# leave every filler line in place.
#
# Asserting byte preservation robustly: the filler alphabet includes repeats and
# blank lines, so a per-line "is a substring" check is too weak to be meaningful
# for duplicates and meaningless for blanks. Instead the property checks the
# stronger structural fact that captures preservation here: the subsequence of
# NON-BLANK filler lines appears, in its original relative order, among the lines
# of the rewritten output. Walking the output lines once and matching each
# non-blank filler in turn proves every such filler line survived verbatim AND
# that their relative order is preserved; blank filler lines carry no
# distinguishing bytes to locate, and the whole-file line-count check below backs
# up that no unrelated line was dropped or added beyond the single import-block
# edit. (By Property 4 the rewrite always fires, so `changed == [owner]`.)


def _subsequence_in_order(needles, haystack):
    """True iff every item of `needles` appears in `haystack`, in that order.

    A single forward walk over `haystack`: advance through it matching each
    `needle` in turn. Because it never rewinds, this asserts both presence of
    every needle AND preservation of their relative order.
    """
    it = iter(haystack)
    return all(any(line == needle for line in it) for needle in needles)


# Feature: r011-pkg-resources, Property 6: Tier 1 preserves every byte outside the edited spans
# Validates: Requirements 3.1, 8.1
@settings(max_examples=200, deadline=None)
@given(spec=_tier1_source_file())
def test_tier1_preserves_every_byte_outside_the_edited_spans(spec):
    """Feature: r011-pkg-resources, Property 6: Tier 1 preserves every byte outside the edited spans.

    For any Tier-1 source file -- its every `pkg_resources` use drawn from the
    canonical rewritable shapes, through either import form, woven with arbitrary
    unrelated filler lines (blanks, comments, unrelated imports, `unrelated_*`
    assignments) -- every byte OUTSIDE the rewritten `pkg_resources` expressions
    and the edited import lines is identical before and after `apply` (Req 3.1,
    8.1). The rewrite is span-local, so each non-blank filler line survives
    verbatim and in its original relative order among the output lines.

    Validates: Requirements 3.1, 8.1
    """
    owner = "src/pkg/core.py"
    # A fresh work directory per generated example (the `tmp_path` fixture is not
    # reset between @given inputs, so build the SourceTree over a per-example
    # temporary directory instead).
    with tempfile.TemporaryDirectory() as tmp:
        src_dir = tree(_Path(tmp), {owner: spec["text"]})

        changed, new = _apply_and_read(src_dir, owner)

        # The file is Tier-1 by construction, so apply rewrote it and reported it.
        assert changed == [owner]

        orig_lines = spec["text"].splitlines()
        new_lines = new.splitlines()

        # Every NON-BLANK filler line survives verbatim and in its original
        # relative order among the output lines: a Tier-1 rewrite edits only the
        # pkg_resources spans and the import block, so the unrelated lines woven
        # around them are byte-for-byte preserved. (Blank filler lines carry no
        # distinguishing bytes to locate individually; the count check below
        # guards against any unrelated line being dropped or added.)
        nonblank_fillers = [f for f in spec["fillers"] if f != ""]
        assert _subsequence_in_order(nonblank_fillers, new_lines)

        # Each distinct non-blank filler line appears in the output at least as
        # many times as in the original -- none was dropped (a stronger statement
        # than mere presence for filler values that legitimately repeat).
        from collections import Counter

        orig_counts = Counter(f for f in spec["fillers"] if f != "")
        new_counts = Counter(line for line in new_lines if line != "")
        for filler, n in orig_counts.items():
            assert new_counts[filler] >= n

        # The rewrite is span-local: it edits only the pkg_resources use spans and
        # the single import block. The use statements are rewritten in place (one
        # line each, same line count) and the import line is replaced by at most
        # one stdlib import (or removed), so the total line count changes by no
        # more than that single import-block edit -- never by touching an
        # unrelated filler line.
        assert abs(len(new_lines) - len(orig_lines)) <= 1

# --- task 15.7: Property 7 -- Tier 2 adds exactly one deduped setuptools pin
#     and never rewrites source
#
# The example tests in task 12 pin specific Tier-2 inputs to exact rewritten
# metadata; this Hypothesis property generalizes the Tier-2 guarantee across the
# whole space of non-Tier-1 files paired with every editable metadata shape. A
# file whose `pkg_resources` use is outside the Tier-1 set makes NO source
# rewrite; instead r011 adds the Tier_2_Pin `setuptools<82` to the package's
# declared dependencies, deduped by distribution name -- and only there.
#
# The property fixes the end state across two cases driven by whether the
# generated dependency list already declares `setuptools`:
#
#   * No existing setuptools entry -> `setuptools<82` is added to the dependency
#     list EXACTLY ONCE, every pre-existing entry is preserved, the SOURCE file is
#     byte-for-byte unchanged, and ONLY the dependency-list region of the metadata
#     file changed (Req 4.1, 8.2).
#   * An existing setuptools entry (by name, case-insensitively, ignoring any
#     specifier -- `setuptools`, `setuptools>=X`, `setuptools==X`, `Setuptools`)
#     -> the metadata file is byte-for-byte unchanged, nothing is reported
#     changed, no duplicate is appended and no existing specifier is tightened
#     (Req 4.2). The source file is likewise unchanged.
#
# Two reusable strategies are built (kept available for task 15.8):
#   * `_tier2_source_file()` returns a source file whose only `pkg_resources` use
#     is a NON-Tier-1 member (an attribute accessed as a value, or a member
#     accessed-but-not-called), plus the member name used -- so the file
#     classifies Tier 2.
#   * `_metadata_with_deps()` returns one editable metadata file (a `setup.py`
#     list literal, a `setup.cfg` block, or a `pyproject.toml` array) carrying a
#     randomized set of other dependency entries, with or without an existing
#     `setuptools` entry in a randomized specifier form -- plus the facts the
#     property reads: the relpath, whether setuptools is already present, the
#     list of pre-existing bare dependency names, and a split of the file into
#     (before-region, dependency-region, after-region) so "only the dependency
#     region changed" is checkable without depending on exact append spacing.

# Non-Tier-1 `pkg_resources` members: attributes accessed as a value
# (`working_set`, `WorkingSet`) and an exception class referenced as a value
# (`DistributionNotFound`). None of these is in the Tier-1 rewrite set, so any
# file using one classifies Tier 2. A member "accessed but not called" (bound to
# a name, or used in an `except`/attribute context) is likewise non-Tier-1.
_NON_TIER1_MEMBERS = (
    "working_set",
    "WorkingSet",
    "DistributionNotFound",
)


@st.composite
def _tier2_source_file(draw):
    """Compose a non-Tier-1 `pkg_resources` source file (reusable for 15.7-15.8).

    Returns a dict with:
      - ``text``: the full source file; its only `pkg_resources` use is a
        NON-Tier-1 member, so the file classifies Tier 2 (no source rewrite);
      - ``member``: the canonical non-Tier-1 member name used.

    The member is either accessed as a value through the qualified import form
    (`pkg_resources.<member>`, optionally via an `as` alias) or referenced as a
    value through the direct import form (`from pkg_resources import <member>`),
    never *called* as a Tier-1 rewrite shape -- so the classifier always lands on
    Tier 2 rather than Tier 1.
    """
    member = draw(st.sampled_from(_NON_TIER1_MEMBERS))
    qualified = draw(st.booleans())

    if qualified:
        use_alias = draw(st.booleans())
        alias = ("pr_" + draw(_SEG)) if use_alias else "pkg_resources"
        import_line = (
            f"import pkg_resources as {alias}" if use_alias
            else "import pkg_resources"
        )
        # Accessed as a value (not called): bound to a name.
        use_stmt = f"_held = {alias}.{member}"
    else:
        binding = ("m_" + draw(_SEG)) if draw(st.booleans()) else member
        import_line = (
            f"from pkg_resources import {member}"
            if binding == member
            else f"from pkg_resources import {member} as {binding}"
        )
        use_stmt = f"_held = {binding}"

    text = (
        f"{import_line}\n"
        "\n"
        "def hold():\n"
        f"    {use_stmt}\n"
        "    return _held\n"
    )
    return {"text": text, "member": member}


# Bare dependency names for the pre-existing entries (never `setuptools`, which
# the property controls separately). Lowercased, identifier-ish, deduped by the
# strategy so no two generated entries share a name.
_DEP_NAME = st.from_regex(r"[a-z][a-z0-9_\-]{0,10}", fullmatch=True)

# A pre-existing setuptools entry in a randomized specifier form -- the dedupe
# target. Case is randomized too (`Setuptools`, `SETUPTOOLS`) because dedupe is
# case-insensitive by name.
_SETUPTOOLS_ENTRY = st.one_of(
    st.just("setuptools"),
    st.builds(lambda op, v: f"setuptools{op}{v}",
              st.sampled_from([">=", "==", "<=", "~=", ">", "<"]),
              st.from_regex(r"[0-9]{1,2}(\.[0-9]{1,2}){0,2}", fullmatch=True)),
    st.sampled_from(["Setuptools", "SETUPTOOLS", "SetupTools>=40"]),
)


@st.composite
def _metadata_with_deps(draw):
    """Compose one editable metadata file with a randomized dependency list.

    Returns a dict with:
      - ``rel`` / ``text``: the metadata relpath (`setup.py` / `setup.cfg` /
        `pyproject.toml`) and its full text;
      - ``has_setuptools``: whether the dependency list already declares
        `setuptools` (in any specifier/case form);
      - ``existing_names``: the lowercased bare names of every pre-existing
        dependency entry (what must survive unchanged);
      - ``before`` / ``region`` / ``after``: the metadata text split into the
        bytes before the dependency-list region, the dependency-list region
        itself, and the bytes after it -- so "only the dependency region changed"
        can be asserted without depending on exact append spacing.

    The dependency list carries 0-3 other entries and, when `has_setuptools`,
    one `setuptools` entry in a randomized specifier/case form inserted at a
    randomized position among them.
    """
    fmt = draw(st.sampled_from(["setup.py", "setup.cfg", "pyproject.toml"]))

    # 1-3 distinct non-setuptools dependency names. At least one entry is drawn
    # so every generated dependency list is non-empty: an empty `setup.cfg`
    # `install_requires =` block (no entries, no inline value) has no anchor to
    # append after and r010's helper legitimately REFUSES it -- that empty-list
    # refuse edge is Property 9's territory, not Property 7's. A non-empty list
    # also makes the "every pre-existing entry is preserved" claim meaningful.
    others = draw(
        st.lists(_DEP_NAME, min_size=1, max_size=3, unique=True).filter(
            lambda xs: all(x.lower() != "setuptools" for x in xs)
        )
    )

    has_setuptools = draw(st.booleans())
    entries = list(others)
    if has_setuptools:
        setuptools_entry = draw(_SETUPTOOLS_ENTRY)
        pos = draw(st.integers(min_value=0, max_value=len(entries)))
        entries.insert(pos, setuptools_entry)

    existing_names = [e.split("[")[0]
                       .split(">=")[0].split("==")[0].split("<=")[0]
                       .split("~=")[0].split(">")[0].split("<")[0]
                       .strip().lower()
                      for e in entries]

    if fmt == "setup.py":
        quoted = ", ".join(f'"{e}"' for e in entries)
        before = (
            "from setuptools import setup\n"
            "\n"
            "setup(\n"
            '    name="pkg",\n'
            "    install_requires="
        )
        region = f"[{quoted}]"
        after = (
            ",\n"
            ")\n"
        )
    elif fmt == "pyproject.toml":
        quoted = ", ".join(f'"{e}"' for e in entries)
        before = (
            "[project]\n"
            'name = "pkg"\n'
            "dependencies = "
        )
        region = f"[{quoted}]"
        after = "\n"
    else:  # setup.cfg
        before = (
            "[options]\n"
            "install_requires =\n"
        )
        region = "".join(f"    {e}\n" for e in entries)
        after = ""

    text = before + region + after
    return {
        "rel": fmt,
        "text": text,
        "has_setuptools": has_setuptools,
        "existing_names": existing_names,
        "before": before,
        "region": region,
        "after": after,
    }


def _dep_region_pin_count(region_text):
    """Count quoted / indented `setuptools<82` dependency entries in a region.

    Counts the pin as a dependency-list entry only: the quoted string
    `"setuptools<82"` / `'setuptools<82'` (setup.py / pyproject arrays) or an
    indented `setuptools<82` continuation line (setup.cfg). This never counts a
    `from setuptools import setup` line, which carries no `<82` and is outside the
    dependency region anyway.
    """
    quoted = region_text.count('"setuptools<82"') + region_text.count("'setuptools<82'")
    cfg_lines = sum(
        1 for line in region_text.splitlines() if line.strip() == "setuptools<82"
    )
    # A quoted entry and an indented cfg line are mutually exclusive per format,
    # so summing never double-counts the same occurrence.
    return quoted + cfg_lines


# Feature: r011-pkg-resources, Property 7: Tier 2 adds exactly one deduped setuptools pin and never rewrites source
# Validates: Requirements 4.1, 4.2, 8.2
@settings(max_examples=200, deadline=None)
@given(spec=_tier2_source_file(), meta=_metadata_with_deps())
def test_tier2_adds_exactly_one_deduped_setuptools_pin_and_never_rewrites_source(
    spec, meta
):
    """Feature: r011-pkg-resources, Property 7: Tier 2 adds exactly one deduped setuptools pin and never rewrites source.

    For any source file whose only `pkg_resources` use is a NON-Tier-1 member
    (so the file classifies Tier 2), paired with any editable metadata shape
    (`setup.py` list literal / `setup.cfg` block / `pyproject.toml` array)
    carrying a randomized dependency list:

      * the SOURCE file is byte-for-byte unchanged -- Tier 2 never rewrites
        source (Req 8.2);
      * when the list does NOT already declare `setuptools`, `setuptools<82` is
        added to the dependency list EXACTLY ONCE, every pre-existing entry is
        preserved, and ONLY the dependency-list region of the metadata file
        changed (Req 4.1);
      * when the list DOES already declare `setuptools` (by name,
        case-insensitively, ignoring any specifier), the metadata file is
        byte-for-byte unchanged, nothing is reported changed, and no duplicate or
        tightened entry is produced (Req 4.2).

    Validates: Requirements 4.1, 4.2, 8.2
    """
    owner = "src/pkg/core.py"
    with tempfile.TemporaryDirectory() as tmp:
        src_dir = recording_tree(
            _Path(tmp), {owner: spec["text"], meta["rel"]: meta["text"]}
        )

        changed = R011.apply(
            src_dir, ctx={"owner_file": owner, "first_error": PKG_ERR}
        )

        new_source = src_dir.read(owner)
        new_meta = src_dir.read(meta["rel"])

        # Tier 2 never rewrites source: the owner is byte-for-byte unchanged and
        # still imports and uses pkg_resources (Req 8.2).
        assert new_source == spec["text"]
        assert "pkg_resources" in new_source
        # The source file was never written -- only metadata (or nothing) is.
        assert owner not in src_dir.writes

        if meta["has_setuptools"]:
            # Req 4.2: setuptools already declared -> the metadata file is
            # byte-for-byte unchanged, nothing reported, nothing written.
            assert new_meta == meta["text"]
            assert changed == []
            assert src_dir.writes == []
            # No pin entry was appended and no existing entry was tightened: the
            # byte-for-byte equality above already proves the file is identical
            # to the original (no second/duplicate `setuptools` pin was added
            # and no existing entry was altered).
        else:
            # Req 4.1: setuptools absent -> the pin was added to the dependency
            # list exactly once, and only the metadata file is reported changed.
            assert changed == [meta["rel"]]
            assert src_dir.writes == [meta["rel"]]

            # The bytes before and after the dependency-list region are
            # unchanged: only the dependency region was edited (Req 4.1).
            assert new_meta.startswith(meta["before"])
            assert new_meta.endswith(meta["after"])
            new_region = new_meta[len(meta["before"]): len(new_meta) - len(meta["after"])]

            # Exactly one `setuptools<82` dependency entry was added.
            assert _dep_region_pin_count(new_region) == 1

            # Every pre-existing entry is preserved: each original bare name still
            # appears as a dependency entry in the edited region.
            for name in meta["existing_names"]:
                assert name in new_region

# --- task 15.8: Property 8 -- exactly one tier per file
#
# Properties 4-6 pin what Tier 1 does and Property 7 pins what Tier 2 does; this
# property pins the decision between them: per file the rule applies at most ONE
# of a Tier-1 source rewrite or a Tier-2 metadata pin -- never both -- and
# otherwise refuses (Req 8.3). The decision is total and mutually exclusive: for
# a single `apply` exactly one of {source rewritten, metadata pinned, nothing
# written} holds, and "source rewritten" and "metadata pinned" are never both
# true.
#
# The input space spans all three file classes the decision must separate,
# composed from the strategies the earlier properties built:
#   * a Tier-1 file (`_tier1_source_file()` from 15.4) -- every use rewritable;
#   * a Tier-2 file (`_tier2_source_file()` from 15.7) -- its only use non-Tier-1;
#   * a MIXED file (`_mixed_source_file()` below) -- uses BOTH a Tier-1 member AND
#     a non-Tier-1 member, which the rule must send ENTIRELY to Tier 2 (because
#     one member is outside the rewrite set), never splitting across tiers.
# Each is paired with editable build metadata (`_metadata_with_deps()` from 15.7)
# that does NOT already declare `setuptools`, so a Tier-2 pin, when it applies,
# actually writes the metadata file (the dedupe no-op of an existing setuptools
# entry is Property 7's territory, not this one -- here an editable, pinnable
# target makes the Tier-2 outcome observable as a metadata write).
#
# The outcome is classified purely by inspecting the RecordingSourceTree's
# recorded `writes` list: the owner path written is the Tier-1 outcome, the
# metadata path written is the Tier-2 outcome, an empty writes list is the Refuse
# outcome. The property asserts source-written and metadata-written are mutually
# exclusive and that exactly one of the three outcomes holds, then pins which
# outcome each file class produces: a Tier-1 file -> source written and metadata
# untouched; a Tier-2 or mixed file -> metadata pinned and source untouched.


@st.composite
def _mixed_source_file(draw):
    """Compose a file that uses BOTH a Tier-1 and a non-Tier-1 `pkg_resources` member.

    Returns a dict with:
      - ``text``: the full source file. It binds `pkg_resources` (qualified
        form, optionally via an `as` alias) and then uses it twice: once through
        a canonical Tier-1 member shape (normally rewritten) and once through a
        non-Tier-1 member accessed as a value (outside the rewrite set).

    Because one of the two members is outside the Tier_1_Rewrite_Set, the whole
    file is non-Tier-1 and must fall ENTIRELY to Tier 2 -- never split across
    tiers. The two uses are composed from the same Tier-1 / non-Tier-1 member
    strategies the earlier properties use, through a single qualified import
    block so the file is always syntactically valid and its alias unambiguous.
    """
    use_alias = draw(st.booleans())
    alias = ("pr_" + draw(_SEG)) if use_alias else "pkg_resources"
    import_line = (
        f"import pkg_resources as {alias}" if use_alias else "import pkg_resources"
    )

    # One Tier-1 use (any canonical rewritable member, qualified form).
    t1_member = draw(st.sampled_from(_TIER1_MEMBERS))
    t1_args, _is_resource = _tier1_call_members_for(t1_member, draw)
    t1_expr = _tier1_use(
        t1_member, t1_args, qualified=True, alias=alias, direct_binding=t1_member
    )

    # One non-Tier-1 use (a member accessed as a value), qualified form.
    nt1_member = draw(st.sampled_from(_NON_TIER1_MEMBERS))

    text = (
        f"{import_line}\n"
        "\n"
        f"_v = {t1_expr}\n"
        f"_held = {alias}.{nt1_member}\n"
    )
    return {"text": text}


# Metadata that is editable AND has no existing `setuptools` entry, so a Tier-2
# pin, when it applies, actually writes the metadata file (making the Tier-2
# outcome observable as a metadata write rather than a dedupe no-op).
_PINNABLE_METADATA = _metadata_with_deps().filter(
    lambda m: not m["has_setuptools"]
)

# A source file of each class the one-tier decision must separate, tagged with
# the tier it must resolve to: a Tier-1 file ("tier1"), a Tier-2 file ("tier2"),
# or a mixed file ("tier2", because one non-Tier-1 member sends the whole file
# to Tier 2).
_CLASSIFIED_SOURCE = st.one_of(
    _tier1_source_file().map(lambda s: {"text": s["text"], "tier": "tier1"}),
    _tier2_source_file().map(lambda s: {"text": s["text"], "tier": "tier2"}),
    _mixed_source_file().map(lambda s: {"text": s["text"], "tier": "tier2"}),
)


# Feature: r011-pkg-resources, Property 8: Exactly one tier per file
# Validates: Requirements 8.3
@settings(max_examples=200, deadline=None)
@given(src=_CLASSIFIED_SOURCE, meta=_PINNABLE_METADATA)
def test_exactly_one_tier_per_file(src, meta):
    """Feature: r011-pkg-resources, Property 8: Exactly one tier per file.

    For any source file -- a Tier-1 file, a Tier-2 file, or a MIXED file that
    uses both a Tier-1 and a non-Tier-1 member -- paired with editable build
    metadata that does not already declare `setuptools`, `apply` applies AT MOST
    ONE of a Tier-1 source rewrite or a Tier-2 metadata pin, never both, and
    otherwise refuses (Req 8.3).

    The outcome is classified by the RecordingSourceTree's recorded writes: the
    source file written is the Tier-1 outcome, the metadata file written is the
    Tier-2 outcome, nothing written is the Refuse outcome. Exactly one of those
    three holds for a single apply, and source-written and metadata-written are
    never both true. A Tier-1 file yields the Tier-1 outcome (source written,
    metadata untouched); a Tier-2 or mixed file yields the Tier-2 outcome
    (metadata pinned, source untouched).

    Validates: Requirements 8.3
    """
    owner = "src/pkg/core.py"
    with tempfile.TemporaryDirectory() as tmp:
        src_dir = recording_tree(
            _Path(tmp), {owner: src["text"], meta["rel"]: meta["text"]}
        )

        changed = R011.apply(
            src_dir, ctx={"owner_file": owner, "first_error": PKG_ERR}
        )

        writes = src_dir.writes
        source_written = owner in writes
        metadata_written = meta["rel"] in writes
        nothing_written = writes == []

        # At most one tier applied: a Tier-1 source rewrite and a Tier-2 metadata
        # pin are never both produced by a single apply (Req 8.3).
        assert not (source_written and metadata_written)

        # The decision is total: exactly one of {source rewritten, metadata
        # pinned, nothing written} holds.
        assert [source_written, metadata_written, nothing_written].count(True) == 1

        # `changed` agrees with the observed writes -- the reported change is the
        # single tier's write, and a refuse reports nothing.
        if source_written:
            assert changed == [owner]
        elif metadata_written:
            assert changed == [meta["rel"]]
        else:
            assert changed == []

        if src["tier"] == "tier1":
            # A Tier-1 file yields the Tier-1 outcome: the source file was
            # rewritten and the metadata file was left untouched.
            assert source_written
            assert not metadata_written
            assert meta["rel"] not in writes
            assert src_dir.read(meta["rel"]) == meta["text"]
        else:
            # A Tier-2 or mixed file yields the Tier-2 outcome: the metadata file
            # was pinned and the source file was left untouched. Because the
            # metadata is editable and carries no existing setuptools entry, the
            # pin applies, so the Tier-2 outcome is observed as a metadata write.
            assert metadata_written
            assert not source_written
            assert owner not in writes
            assert src_dir.read(owner) == src["text"]
            assert "setuptools<82" in src_dir.read(meta["rel"])

# --- task 15.9: Property 9 -- a refuse leaves the tree byte-for-byte unchanged
#
# Properties 4-8 pin the two acting outcomes (Tier 1, Tier 2) and that at most
# one applies per file; this property pins the THIRD outcome -- Refuse -- as a
# total no-op: whenever r011 cannot act unambiguously it writes nothing, returns
# an empty changed list, and leaves EVERY file in the tree byte-for-byte
# unchanged (Req 3.2, 6.1, 6.2, 6.3, 6.4, 7.2). The Refuse_Path never guesses,
# synthesizes a metadata file, or half-applies an edit.
#
# The generator draws a refuse-triggering tree from the four categories the
# design enumerates, each a distinct reason the rule declines:
#   * an UNPARSEABLE owning source file -- Python-2-only syntax (`print "x"`)
#     wrapped with a `pkg_resources` import so the owner still matches, but
#     `ast.parse` cannot read it, so the file is unclassifiable (Req 6.1);
#   * an UNCLASSIFIABLE use -- a bare `import pkg_resources` with no analyzable
#     use the classifier can see, so the rule refuses rather than guess (Req 6.1);
#   * a TIER-2 NEED WITH NOWHERE TO PIN -- a non-Tier-1 member (reusing
#     `_tier2_source_file()` from task 15.7) with NO editable build metadata and
#     no `setup(...)` call to insert into, so there is nowhere to add the pin
#     (Req 6.2, 3.2);
#   * CODE-DEPENDENT METADATA -- a non-Tier-1 member paired with a `setup.py`
#     whose `install_requires` is a dynamically computed value (`get_deps()`),
#     which deciding where to pin would require evaluating; the static readers
#     refuse (Req 7.2, 7.1).
#
# Each generated tree is applied through a RecordingSourceTree so the absence of
# any write is directly observable (`src_dir.writes == []`). The whole tree is
# snapshotted to a {relpath: text} dict BEFORE apply and compared AFTER, so the
# byte-for-byte guarantee covers every file -- the owner AND any metadata file --
# not just the owner.

# An unparseable owning source file: a `pkg_resources` import (so the owner
# matches r011) followed by a Python-2-only `print` statement, which raises
# SyntaxError on `ast.parse` under Python 3.13 -- the file is unclassifiable.
_REFUSE_UNPARSEABLE = st.builds(
    lambda msg: {
        "src/pkg/legacy.py": (
            "import pkg_resources\n"
            "\n"
            f'print "{msg}"\n'  # Python-2 print statement -> SyntaxError on 3.13
            '__version__ = pkg_resources.get_distribution("pkg").version\n'
        ),
    },
    st.from_regex(r"[a-z][a-z0-9 ]{0,20}", fullmatch=True),
)

# An unclassifiable use: a bare `import pkg_resources` whose module is never used
# in any analyzable way (just an unrelated function body), so the classifier sees
# an import present but no use it can map -- the rule refuses rather than guess.
_REFUSE_BARE_UNUSED = st.builds(
    lambda n, v: {
        "src/pkg/core.py": (
            "import pkg_resources\n"
            "\n"
            "def work():\n"
            f"    return {v}\n"
        ),
    },
    _SEG,
    st.integers(min_value=0, max_value=99),
)

# A Tier-2 need with nowhere to pin: a non-Tier-1 `pkg_resources` use (drawn from
# the reusable `_tier2_source_file()` member set) and NO editable build metadata
# anywhere in the tree -- no setup.py / setup.cfg / pyproject.toml and no
# `setup(...)` call to insert install_requires into, so the pin has no home.
_REFUSE_TIER2_NO_METADATA = _tier2_source_file().map(
    lambda spec: {"mypkg/core.py": spec["text"]}
)

# Code-dependent metadata: the same non-Tier-1 Tier-2 need, paired with a
# setup.py whose `install_requires` is a dynamically COMPUTED value -- the result
# of a function call (`get_deps()`) with no inline list literal and no static
# anchor. Deciding where to add the pin would require evaluating that call
# (running package code), which the static readers refuse to do.
_REFUSE_COMPUTED_METADATA = _tier2_source_file().map(
    lambda spec: {
        "src/pkg/core.py": spec["text"],
        "setup.py": (
            "from setuptools import setup\n"
            "from _deps import get_deps\n"
            "\n"
            "setup(\n"
            '    name="pkg",\n'
            "    install_requires=get_deps(),\n"
            ")\n"
        ),
    }
)

# Every refuse-triggering tree, one strategy spanning the four categories.
_REFUSE_TREE = st.one_of(
    _REFUSE_UNPARSEABLE,
    _REFUSE_BARE_UNUSED,
    _REFUSE_TIER2_NO_METADATA,
    _REFUSE_COMPUTED_METADATA,
)

# The owner file is always the sole `.py` source in the generated tree (the
# metadata file, when present, is never the owner). Picking it from the tree keys
# keeps the owner in lockstep with whichever category was drawn.
def _owner_of(files):
    """Return the single package-source `.py` owner in a refuse-tree."""
    py_sources = [
        rel for rel in files
        if rel.endswith(".py") and rel not in ("setup.py",)
    ]
    assert len(py_sources) == 1, py_sources
    return py_sources[0]


# Feature: r011-pkg-resources, Property 9: A refuse leaves the tree byte-for-byte unchanged
# Validates: Requirements 3.2, 6.1, 6.2, 6.3, 6.4, 7.2
@settings(max_examples=200, deadline=None)
@given(files=_REFUSE_TREE)
def test_refuse_leaves_the_tree_byte_for_byte_unchanged(files):
    """Feature: r011-pkg-resources, Property 9: A refuse leaves the tree byte-for-byte unchanged.

    For any refuse-triggering input -- an unparseable owning source file, a bare
    `import pkg_resources` with no analyzable use, a Tier-2 need with no editable
    build metadata and no `setup(...)` call to add one to, or a Tier-2 need paired
    with a dynamically computed `install_requires` -- `apply` takes the
    Refuse_Path: it writes nothing (no `SourceTree.write` is issued), returns an
    empty changed list, and leaves EVERY file in the tree byte-for-byte unchanged
    (Req 3.2, 6.1, 6.2, 6.3, 6.4, 7.2). The rule never guesses, synthesizes a
    metadata file, or half-applies a rewrite or pin.

    Validates: Requirements 3.2, 6.1, 6.2, 6.3, 6.4, 7.2
    """
    owner = _owner_of(files)
    # A fresh work directory per generated example (the `tmp_path` fixture is not
    # reset between @given inputs, so build the SourceTree over a per-example
    # temporary directory instead).
    with tempfile.TemporaryDirectory() as tmp:
        src_dir = recording_tree(_Path(tmp), files)

        # Snapshot every file's bytes BEFORE apply so the byte-for-byte guarantee
        # can be checked across the whole tree, not just the owner.
        before = {rel: src_dir.read(rel) for rel in files}

        changed = R011.apply(
            src_dir, ctx={"owner_file": owner, "first_error": PKG_ERR}
        )

        # Refuse is a total no-op: nothing reported changed and nothing written.
        assert changed == []
        assert src_dir.writes == []

        # Every file in the tree is byte-for-byte unchanged -- the owner AND any
        # metadata file present.
        after = {rel: src_dir.read(rel) for rel in files}
        assert after == before

        # No metadata file was synthesized out of thin air for a tree that had
        # none (the no-editable-metadata refuse category creates nothing).
        if "setup.py" not in files:
            assert not src_dir.exists("setup.py")
            assert not src_dir.exists("setup.cfg")
            assert not src_dir.exists("pyproject.toml")

# --- task 15.10: Property 10 -- the rule never writes a test path
#
# The never-touch-tests policy (Req 9.1, 9.2, 9.3) is the subject of example
# tests in task 13; this Hypothesis property generalizes it across the whole
# input space the rule acts on. Whatever file the rule classifies -- a Tier-1
# source file (rewritten in place), a Tier-2 source file paired with editable
# build metadata (pinned), or a file whose ONLY `pkg_resources` use lives in a
# test file (out of source-rewrite scope) -- `apply` must never write a test
# path. The guarantee has three strands, all checkable on a RecordingSourceTree:
#
#   * No write targets a test path. Every relpath the rule writes is run through
#     the engine's own `is_test_path`; none may be a guarded test path
#     (`tests/`, `test/`, `test_*.py`, `*_test.py`, `conftest.py`). This is the
#     direct statement of Req 9.1 ("write only through `SourceTree.write`" AND
#     skip any test path) and Req 9.3 (metadata, when written, is non-test build
#     source -- never a test path).
#   * Every write goes through `SourceTree.write`. The RecordingSourceTree is a
#     subclass whose overridden `write` is the ONLY place bytes are written to
#     the tree, and it records every such call; so the recorded `writes` list is
#     by construction the complete and only set of writes the rule issued. The
#     property makes that inherent fact observable: the tree's files change ONLY
#     at recorded write relpaths (every file NOT in `writes` is byte-for-byte
#     unchanged before vs after), so no write bypassed the guarded channel.
#   * A test-only use leaves the tree unchanged. When the sole `pkg_resources`
#     use is in a test file and the error's owner is that test path, the rule is
#     out of scope: it makes no change, writes nothing, reports an empty changed
#     list, and leaves the test file (and the whole tree) byte-for-byte unchanged
#     (Req 9.2).
#
# The input generator spans the three classes. The test-owner tree places the
# `pkg_resources`-using file at a guarded test path drawn from task 15.2's
# test-path strategies (`_TEST_OWNER`) and sets the ctx owner to that same path,
# so both the matcher's gate and apply's structural backstop decline. The
# Tier-1, Tier-2, and metadata source trees reuse `_tier1_source_file()`,
# `_tier2_source_file()`, and `_metadata_with_deps()`; their owner is a fixed
# package-source path, so the rule acts and any write it issues (source rewrite
# or metadata pin) must still miss every test path.


@st.composite
def _never_write_test_tree(draw):
    """Draw a (files, owner) tree spanning the three input classes for Property 10.

    Returns a dict with:
      - ``files``: the {relpath: text} tree to build;
      - ``owner``: the ctx owner_file for the apply call;
      - ``owner_is_test``: True iff the owner is a guarded test path (the
        test-only class), False for the acting Tier-1 / Tier-2 classes.

    The three classes:
      * ``test_only`` -- the sole `pkg_resources` use lives in a test file placed
        at a guarded test path (from task 15.2's `_TEST_OWNER`), and the ctx
        owner is that test path. The rule is out of source-rewrite scope.
      * ``tier1`` -- a Tier-1 source file at a package-source path; the rule
        rewrites it in place.
      * ``tier2`` -- a Tier-2 source file at a package-source path paired with an
        editable metadata file; the rule pins `setuptools<82` in the metadata.
    """
    kind = draw(st.sampled_from(["test_only", "tier1", "tier2"]))

    if kind == "test_only":
        # The sole pkg_resources use lives in a test file at a guarded test path.
        test_owner = draw(_TEST_OWNER)
        test_src = (
            "import pkg_resources\n"
            "\n"
            "def test_version():\n"
            '    assert pkg_resources.get_distribution("pkg").version\n'
        )
        return {
            "files": {test_owner: test_src},
            "owner": test_owner,
            "owner_is_test": True,
        }

    owner = "src/pkg/core.py"
    if kind == "tier1":
        spec = draw(_tier1_source_file())
        return {
            "files": {owner: spec["text"]},
            "owner": owner,
            "owner_is_test": False,
        }

    # tier2: a non-Tier-1 source file paired with an editable metadata file.
    spec = draw(_tier2_source_file())
    meta = draw(_metadata_with_deps())
    return {
        "files": {owner: spec["text"], meta["rel"]: meta["text"]},
        "owner": owner,
        "owner_is_test": False,
    }


# Feature: r011-pkg-resources, Property 10: The rule never writes a test path
# Validates: Requirements 9.1, 9.2, 9.3
@settings(max_examples=200, deadline=None)
@given(tree_spec=_never_write_test_tree())
def test_rule_never_writes_a_test_path(tree_spec):
    """Feature: r011-pkg-resources, Property 10: The rule never writes a test path.

    For any input -- a Tier-1 source file the rule rewrites, a Tier-2 source file
    whose metadata the rule pins, or a file whose only `pkg_resources` use lives
    in a test file -- `apply` never writes a test path. No recorded write
    satisfies `engine.guard.is_test_path` (Req 9.1, 9.3); every write goes
    through the guarded `SourceTree.write` channel, which the RecordingSourceTree
    makes observable by recording every write, so the tree's files change ONLY at
    recorded write relpaths (Req 9.1). When the sole use is in a test file the
    rule is out of scope: it writes nothing, reports an empty changed list, and
    leaves the test file -- and the whole tree -- byte-for-byte unchanged
    (Req 9.2).

    Validates: Requirements 9.1, 9.2, 9.3
    """
    files = tree_spec["files"]
    owner = tree_spec["owner"]

    # A fresh work directory per generated example (the `tmp_path` fixture is not
    # reset between @given inputs, so build the SourceTree over a per-example
    # temporary directory instead).
    with tempfile.TemporaryDirectory() as tmp:
        src_dir = recording_tree(_Path(tmp), files)

        # Snapshot every file's bytes BEFORE apply so the "changed only where
        # written" check covers the whole tree.
        before = {rel: src_dir.read(rel) for rel in files}

        changed = R011.apply(
            src_dir, ctx={"owner_file": owner, "first_error": PKG_ERR}
        )

        after = {rel: src_dir.read(rel) for rel in files}

        # No write targets a test path: every recorded write relpath is a
        # non-test path (Req 9.1, 9.3).
        assert all(not is_test_path(rel) for rel in src_dir.writes)

        # Every reported change was a recorded write through SourceTree.write --
        # the rule writes only through the guarded channel the double records.
        assert set(changed) <= set(src_dir.writes)

        # The tree's files change ONLY at recorded write relpaths: every file NOT
        # in `writes` is byte-for-byte unchanged, so no write bypassed the
        # guarded (and recorded) `SourceTree.write` channel.
        for rel in files:
            if rel not in src_dir.writes:
                assert after[rel] == before[rel]

        if tree_spec["owner_is_test"]:
            # Req 9.2: the sole use lives in a test file -> out of source-rewrite
            # scope. Nothing is written, nothing is reported, and the test file
            # (the whole tree) is byte-for-byte unchanged.
            assert changed == []
            assert src_dir.writes == []
            assert after == before
            # The owner really is a guarded test path (strategy invariant).
            assert is_test_path(owner)

# --- task 15.11: Property 11 -- every reported change was written, and every
#     write is reported
#
# Properties 4-10 pin WHAT the rule changes (Tier 1, Tier 2, Refuse, and the
# never-touch-tests guarantee); this property pins the bookkeeping that ties the
# returned `changed` list to the actual writes: for ANY input the reported
# changes and the recorded writes are the SAME set -- a bijection. Every relpath
# r011 reports as changed was written through `SourceTree.write` during that call
# (changed is a subset of the recorded writes -- no file is reported without
# being written), and every file written through `SourceTree.write` appears in
# the returned changed list (the recorded writes are a subset of changed -- no
# write goes unreported). Together: `set(changed) == set(writes)` (Req 2.6, 4.4).
#
# The input generator composes across all three tree kinds the earlier
# properties built, so the bijection is exercised on every outcome -- a Tier-1
# rewrite (the owner is written and reported), a Tier-2 pin (the metadata file is
# written and reported), and a Refuse (nothing written, nothing reported, so both
# sets are empty). It reuses `_tier1_source_file()`, `_tier2_source_file()` with
# `_metadata_with_deps()`, and the refuse strategies (`_REFUSE_TREE`) from task
# 15.9. Each tree is applied through a RecordingSourceTree, whose overridden
# `write` is the single channel every tier uses and which records each written
# relpath -- so `src_dir.writes` is by construction the complete set of writes
# the rule issued, and the property compares it directly against `changed`.


@st.composite
def _any_apply_tree(draw):
    """Draw a (files, owner) tree spanning Tier-1, Tier-2, and Refuse inputs.

    Returns a dict with ``files`` (the {relpath: text} tree to build) and
    ``owner`` (the ctx owner_file for the apply call). The three kinds compose the
    strategies the earlier properties built:
      * ``tier1`` -- a Tier-1 source file (`_tier1_source_file()`) at a
        package-source owner; apply rewrites and reports the owner.
      * ``tier2`` -- a Tier-2 source file (`_tier2_source_file()`) paired with an
        editable metadata file (`_metadata_with_deps()`); apply pins and reports
        the metadata (or, when setuptools is already declared, writes/reports
        nothing -- still a valid bijection with both sets empty).
      * ``refuse`` -- a refuse-triggering tree (`_REFUSE_TREE` from task 15.9);
        apply writes and reports nothing.
    """
    kind = draw(st.sampled_from(["tier1", "tier2", "refuse"]))

    if kind == "tier1":
        owner = "src/pkg/core.py"
        spec = draw(_tier1_source_file())
        return {"files": {owner: spec["text"]}, "owner": owner}

    if kind == "tier2":
        owner = "src/pkg/core.py"
        spec = draw(_tier2_source_file())
        meta = draw(_metadata_with_deps())
        return {
            "files": {owner: spec["text"], meta["rel"]: meta["text"]},
            "owner": owner,
        }

    # refuse: reuse task 15.9's refuse-tree strategy; its owner is the single
    # package-source `.py` file (never the metadata file).
    files = draw(_REFUSE_TREE)
    return {"files": files, "owner": _owner_of(files)}


# Feature: r011-pkg-resources, Property 11: Every reported change was written, and every write is reported
# Validates: Requirements 2.6, 4.4
@settings(max_examples=200, deadline=None)
@given(tree_spec=_any_apply_tree())
def test_every_reported_change_was_written_and_every_write_is_reported(tree_spec):
    """Feature: r011-pkg-resources, Property 11: Every reported change was written, and every write is reported.

    For ANY input -- a Tier-1 source file the rule rewrites, a Tier-2 source file
    whose metadata the rule pins, or a refuse-triggering tree -- the returned
    `changed` list and the files actually written through `SourceTree.write` are
    the SAME set. Every reported change was written (changed is a subset of the
    recorded writes: no file is reported without being written), and every write
    is reported (the recorded writes are a subset of changed: no write goes
    unreported), i.e. `set(changed) == set(writes)` (Req 2.6, 4.4). The
    RecordingSourceTree records every `SourceTree.write`, so `src_dir.writes` is
    the complete and only set of writes the rule issued.

    Validates: Requirements 2.6, 4.4
    """
    files = tree_spec["files"]
    owner = tree_spec["owner"]

    # A fresh work directory per generated example (the `tmp_path` fixture is not
    # reset between @given inputs, so build the SourceTree over a per-example
    # temporary directory instead).
    with tempfile.TemporaryDirectory() as tmp:
        src_dir = recording_tree(_Path(tmp), files)

        changed = R011.apply(
            src_dir, ctx={"owner_file": owner, "first_error": PKG_ERR}
        )

        writes = src_dir.writes

        # Every reported change was written through SourceTree.write during this
        # apply -- no file is reported changed without a corresponding write.
        assert set(changed) <= set(writes)

        # Every write through SourceTree.write is reported in the changed list --
        # no write goes unreported.
        assert set(writes) <= set(changed)

        # Together: the reported changes and the actual writes are the same set --
        # a bijection between reported changes and writes (Req 2.6, 4.4).
        assert set(changed) == set(writes)

        # The rule issues a single write per changed file: no relpath is written
        # more than once (the implementation guarantees one write per file), so
        # the recorded writes list has no duplicates and lines up one-to-one with
        # the reported changes.
        assert len(writes) == len(set(writes))
        assert len(changed) == len(set(changed))


# --- reviewer probes: concrete syntax forms and re-application invariants -----

def test_reviewer_get_distribution_forms_compile_and_are_idempotent(tmp_path):
    """Both requested get_distribution forms become valid stdlib-only source."""
    cases = {
        "src/pkg/qualified.py": (
            "import pkg_resources\n"
            "version = pkg_resources.get_distribution('foo').version\n"
        ),
        "src/pkg/direct.py": (
            "from pkg_resources import get_distribution\n"
            "version = get_distribution(__name__).version\n"
        ),
    }
    src_dir = tree(tmp_path, cases)

    for owner, original in cases.items():
        assert R011.apply(src_dir, ctx={"owner_file": owner}) == [owner]
        rewritten = src_dir.read(owner)
        argument = "'foo'" if "qualified" in owner else "__name__"
        assert f"importlib.metadata.version({argument})" in rewritten
        assert "pkg_resources" not in rewritten
        compile(rewritten, owner, "exec")

        assert R011.apply(src_dir, ctx={"owner_file": owner}) == []
        assert src_dir.read(owner) == rewritten
        assert rewritten != original


def test_distribution_not_found_handler_is_never_half_rewritten(tmp_path):
    """An exception API outside Tier 1 sends the entire file to the pin path."""
    owner = "src/pkg/version.py"
    source = (
        "from pkg_resources import DistributionNotFound, get_distribution\n"
        "try:\n"
        "    version = get_distribution(__name__).version\n"
        "except DistributionNotFound:\n"
        "    version = 'unknown'\n"
    )
    setup = "from setuptools import setup\nsetup(name='pkg', install_requires=[])\n"
    src_dir = tree(tmp_path, {owner: source, "setup.py": setup})

    assert R011.apply(src_dir, ctx={"owner_file": owner}) == ["setup.py"]
    assert src_dir.read(owner) == source
    metadata = src_dir.read("setup.py")
    assert metadata.count("setuptools<82") == 1
    assert "importlib.metadata" not in src_dir.read(owner)

    assert R011.apply(src_dir, ctx={"owner_file": owner}) == []
    assert src_dir.read(owner) == source
    assert src_dir.read("setup.py") == metadata


def test_non_tier1_reviewer_forms_pin_exactly_once_without_source_rewrite(tmp_path):
    """parse_version and dynamic declare_namespace remain intact and get one pin."""
    cases = {
        "src/pkg/parse.py": (
            "from pkg_resources import parse_version\n"
            "parsed = parse_version('1.2.3')\n"
        ),
        "src/pkg/namespace.py": (
            "__import__('pkg_resources').declare_namespace(__name__)\n"
        ),
    }

    for index, (owner, source) in enumerate(cases.items()):
        case_root = tmp_path / str(index)
        setup = "from setuptools import setup\nsetup(name='pkg', install_requires=['wheel'])\n"
        src_dir = tree(case_root, {owner: source, "setup.py": setup})

        assert R011.apply(src_dir, ctx={"owner_file": owner}) == ["setup.py"]
        assert src_dir.read(owner) == source
        metadata = src_dir.read("setup.py")
        assert metadata.count("setuptools<82") == 1
        assert "'wheel'" in metadata

        assert R011.apply(src_dir, ctx={"owner_file": owner}) == []
        assert src_dir.read(owner) == source
        assert src_dir.read("setup.py") == metadata


def test_tier2_existing_setuptools_requirement_is_not_duplicated_on_reapply(tmp_path):
    owner = "src/pkg/legacy.py"
    source = "import pkg_resources\nvalue = pkg_resources.parse_version('1')\n"
    setup = (
        "from setuptools import setup\n"
        "setup(name='pkg', install_requires=['setuptools>=70', 'wheel'])\n"
    )
    src_dir = tree(tmp_path, {owner: source, "setup.py": setup})

    assert R011.apply(src_dir, ctx={"owner_file": owner}) == []
    assert R011.apply(src_dir, ctx={"owner_file": owner}) == []
    assert src_dir.read(owner) == source
    assert src_dir.read("setup.py") == setup
