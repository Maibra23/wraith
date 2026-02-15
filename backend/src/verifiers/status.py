"""Verification status taxonomy.

Three-state verification to distinguish between:
- Actually verified (ran checks, all passed)
- Skipped (no verifier available for this game type)
- Failed (ran checks, found a profitable deviation)
"""

from enum import Enum


class VerificationStatus(str, Enum):
    """
    Three-state verification result.

    VERIFIED = verification ran, confirmed no profitable deviations exist
    SKIPPED = verification not available for this game/solver type
    FAILED = verification ran, found a profitable deviation
    """

    VERIFIED = "verified"
    SKIPPED = "skipped"
    FAILED = "failed"
