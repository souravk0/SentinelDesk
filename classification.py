"""Versioned review heuristics for a single UTC hour of aggregate events."""
from dataclasses import dataclass
from typing import Literal

VERSION = "1.0.0"
LOCKOUT_THRESHOLD = 3
FAILURE_THRESHOLD = 10
Priority = Literal["Elevated", "Routine", "Unknown"]


@dataclass(frozen=True)
class Assessment:
    priority: Priority
    rule: str
    reason: str
    version: str = VERSION
    incident_severity: str = "Unknown"


def classify(category: str, count: int, successes: int | None = None) -> Assessment:
    """A missing group cannot be interpreted as a measured zero."""
    if type(count) is not int or count <= 0:
        return Assessment("Unknown", "missing-count", "No valid hourly count.")
    if category == "account_lockout":
        priority = "Elevated" if count >= LOCKOUT_THRESHOLD else "Routine"
        return Assessment(priority, "lockout-volume",
                          f"{count} lockout events this hour. Review threshold: {LOCKOUT_THRESHOLD}.")
    if category == "login_success":
        return Assessment("Unknown", "success-only",
                          "Success volume alone cannot establish suspicious activity.")
    if category != "login_failure":
        return Assessment("Unknown", "unsupported", "No rule for this category.")
    if type(successes) is not int or successes <= 0:
        return Assessment("Unknown", "missing-context",
                          "No usable success count for this hour. Failure share is unknown.")

    # Compare integer counts to avoid rounding a near miss up to 50%.
    elevated = count >= FAILURE_THRESHOLD and count >= successes
    return Assessment(
        "Elevated" if elevated else "Routine",
        "failure-share",
        f"{count} failures and {successes} successes this hour. "
        f"Elevated at {FAILURE_THRESHOLD}+ failures and at least as many failures as successes.",
    )
