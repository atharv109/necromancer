"""owner_file_of attributes runtime test failures (t001 Blocked_By_Test path).

Regression tests for the runtime-frame extension: a failure raised inside a
test body (no `<path>.py:N: in <module>` import frame) must still attribute
its owner file, so the engine can route it to the policy/blocked branch and
the test modernizer.
"""
from engine.runner import owner_file_of

PYTEST_RUNTIME_FAILURE = """\
_____ TestMetaphone.test_doublemetaphone _____
    def test_word(self):
        self.assertEquals(1, 2)
E       AttributeError: 'MetaphoneTestCase' object has no attribute 'assertEquals'. Did you mean: 'assertEqual'?
/work/src/metaphone-0.6/tests/test_metaphone.py:121: AssertionError
15 failed in 0.04s
"""

PYTEST_SUMMARY_STYLE = """\
FAILED tests/test_app.py::test_compile - AssertionError
tests/test_app.py:12: AssertionError
E       AssertionError: expected 1
2 failed in 0.2s
"""

UNITTEST_FRAME = """\
  File "/work/src_git/tests/test_thing.py", line 88, in test_one
    self.assertEquals(1, 2)
AssertionError: 1 != 2
"""

IMPORT_FRAME_STILL_WINS = """\
pkg/old.py:7: in <module>
    import imghdr
E   ModuleNotFoundError: No module named 'imghdr'
1 error in 0.1s
"""


def test_runtime_assertion_location_attributed():
    err = ("E   AttributeError: 'MetaphoneTestCase' object has no attribute "
           "'assertEquals'. Did you mean: 'assertEqual'?")
    assert owner_file_of(PYTEST_RUNTIME_FAILURE, err) == \
        "/work/src/metaphone-0.6/tests/test_metaphone.py"


def test_short_summary_line_attributed():
    err = "AssertionError: expected 1"
    assert owner_file_of(PYTEST_SUMMARY_STYLE, err) == "tests/test_app.py"


def test_unittest_file_frame_attributed():
    err = "AssertionError: 1 != 2"
    assert owner_file_of(UNITTEST_FRAME, err) == \
        "/work/src_git/tests/test_thing.py"


def test_import_frame_untouched():
    # first_error_of returns the E-prefixed line verbatim, so idx matches and
    # the import-frame pass attributes this before the runtime fallback runs.
    err = "E   ModuleNotFoundError: No module named 'imghdr'"
    assert owner_file_of(IMPORT_FRAME_STILL_WINS, err) == "pkg/old.py"
