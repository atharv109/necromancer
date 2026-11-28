"""Era comparison: did a run the engine calls failed/partial still bring the
package back to how its tests ran on Python 3.8 in its release era?"""


def restored_to_era(rev, era) -> bool:
    """True if the 3.13 run has no failure that didn't already exist on 3.8 in
    the package's era.

    rev: {"after": {passed, failed, errors}, "failing_ids"?: [...]}
    era: {collected, passed, failed, errors, "failing_ids"?: [...]}
    """
    a = rev["after"]
    if a["passed"] + a["failed"] + a["errors"] < era["collected"]:  # no tests may vanish
        return False
    if a["passed"] < era["passed"]:  # nothing that passed then may fail now
        return False
    if a["failed"] + a["errors"] > era["failed"] + era["errors"]:
        return False
    # If per-test IDs exist, every current failure must already have failed then.
    rev_bad, era_bad = rev.get("failing_ids"), era.get("failing_ids")
    if rev_bad is not None and era_bad is not None:
        return set(rev_bad) <= set(era_bad)
    return True
