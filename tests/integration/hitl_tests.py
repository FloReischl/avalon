"""Shared activation helpers for Human-in-the-Loop integration tests."""

import os


HITL_SKIP_REASON = (
    "Set AVALON_RUN_HITL_INTEGRATION=1, yes, or true to run HITL integration tests."
)
_ACTIVE_VALUES = {"1", "yes", "true"}


def is_hitl_tests_active() -> bool:
    """Return whether HITL integration tests were explicitly enabled."""
    return os.environ.get("AVALON_RUN_HITL_INTEGRATION", "").lower() in _ACTIVE_VALUES


def activate_hitl_tests() -> None:
    """Enable HITL integration tests for direct test-script execution."""
    os.environ["AVALON_RUN_HITL_INTEGRATION"] = "1"
