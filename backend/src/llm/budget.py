"""
Daily ceiling on paid AI requests.

The rate limit caps each visitor; this caps everyone together, so a crowd of visitors (or
one visitor with many addresses) cannot spend more than a known amount per day. Every
request sent to Hugging Face is counted, fallback models and JSON re-prompts included.

The count lives in memory: the API runs as one process on one Fly machine. A restart
resets it, which at worst allows one extra day's budget.
"""

import os
from datetime import datetime, timezone

from .exceptions import DailyBudgetExceeded


def _limit_from_env() -> int:
    return max(0, int(os.getenv("HF_DAILY_REQUEST_LIMIT", "1500")))


class DailyRequestBudget:
    def __init__(self, limit: int) -> None:
        self.limit = limit
        self._day = ""
        self._used = 0

    def _roll_over(self) -> None:
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        if today != self._day:
            self._day = today
            self._used = 0

    @property
    def used(self) -> int:
        self._roll_over()
        return self._used

    def exhausted(self) -> bool:
        return self.used >= self.limit

    def spend(self) -> None:
        """Count one request, or raise if today's budget is already used up."""
        if self.exhausted():
            raise DailyBudgetExceeded(f"Daily AI request budget of {self.limit} reached")
        self._used += 1


daily_budget = DailyRequestBudget(_limit_from_env())
