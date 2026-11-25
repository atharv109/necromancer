"""Git-tag lookup tests (pure parts) for engine/source.py."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.source import candidate_refs, pick_ref


def test_candidate_refs_cover_the_three_shapes():
    assert candidate_refs("1.1.0", "unittest2") == ["v1.1.0", "1.1.0", "unittest2-1.1.0"]


def test_pick_ref_matches_v_prefixed_and_bare_tags():
    refs = ["refs/heads/main", "refs/tags/1.1.2", "refs/tags/v0.5.0"]
    assert pick_ref(refs, "1.1.2", "pkg") == "1.1.2"
    assert pick_ref(refs, "0.5.0", "pkg") == "v0.5.0"


def test_pick_ref_name_prefixed_tag():
    refs = ["refs/tags/pkg-2.0.0"]
    assert pick_ref(refs, "2.0.0", "pkg") == "pkg-2.0.0"


def test_pick_ref_returns_none_when_no_tag_matches():
    refs = ["refs/heads/main", "refs/tags/latest"]
    assert pick_ref(refs, "1.2.3", "pkg") is None
