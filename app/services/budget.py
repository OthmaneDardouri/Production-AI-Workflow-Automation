import json
import logging
import os
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from app.config import settings
from app.utils.errors import BudgetExceededError

logger = logging.getLogger(__name__)

# Approximate prices in EUR per 1M tokens (input, output).
# Unknown models are billed at the most expensive rate to stay on the safe side.
MODEL_PRICES_EUR_PER_1M: Dict[str, tuple] = {
    "gpt-4-turbo-preview": (10.00, 30.00),
    "gpt-4-turbo": (10.00, 30.00),
    "gpt-4o": (2.50, 10.00),
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-3.5-turbo": (0.50, 1.50),
}
_WORST_CASE_PRICE = max(MODEL_PRICES_EUR_PER_1M.values(), key=lambda p: p[1])


def estimate_tokens(text: str) -> int:
    """Rough token estimate (~4 characters per token)."""
    return max(1, len(text) // 4)


def estimate_cost_eur(model: str, input_tokens: int, output_tokens: int) -> float:
    price_in, price_out = MODEL_PRICES_EUR_PER_1M.get(model, _WORST_CASE_PRICE)
    return (input_tokens * price_in + output_tokens * price_out) / 1_000_000


@dataclass
class BudgetDecision:
    """What the caller is allowed to do for one LLM call."""

    model: str
    max_tokens: int
    estimated_cost_eur: float
    degraded: bool


class BudgetGuard:
    """Tracks LLM spend and blocks or downgrades calls before money is burned.

    Policy, checked before every call using the worst-case cost
    (full prompt + max_tokens of output):
      * above the per-request cap        -> reject the call
      * above BUDGET_SOFT_LIMIT_PCT       -> switch to the cheap fallback model
      * would pass the daily/monthly cap -> reject the call (HTTP 402)
    Spend is persisted to disk so a restart does not reset the counters.
    """

    def __init__(
        self,
        monthly_limit_eur: float = None,
        daily_limit_eur: float = None,
        per_request_limit_eur: float = None,
        soft_limit_pct: float = None,
        fallback_model: str = None,
        fallback_max_tokens: int = None,
        state_file: Optional[str] = None,
        enabled: bool = None,
    ):
        self.monthly_limit_eur = monthly_limit_eur if monthly_limit_eur is not None else settings.BUDGET_MONTHLY_EUR
        self.daily_limit_eur = daily_limit_eur if daily_limit_eur is not None else settings.BUDGET_DAILY_EUR
        self.per_request_limit_eur = (
            per_request_limit_eur if per_request_limit_eur is not None else settings.BUDGET_PER_REQUEST_EUR
        )
        self.soft_limit_pct = soft_limit_pct if soft_limit_pct is not None else settings.BUDGET_SOFT_LIMIT_PCT
        self.fallback_model = fallback_model or settings.FALLBACK_MODEL
        self.fallback_max_tokens = fallback_max_tokens or settings.FALLBACK_MAX_TOKENS
        self.state_file = state_file if state_file is not None else settings.BUDGET_STATE_FILE
        self.enabled = enabled if enabled is not None else settings.BUDGET_ENABLED

        self._lock = threading.Lock()
        self._state = self._load_state()

    # ------------------------------------------------------------------ state

    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc)

    def _empty_state(self) -> Dict[str, Any]:
        now = self._now()
        return {
            "month": now.strftime("%Y-%m"),
            "day": now.strftime("%Y-%m-%d"),
            "month_spent_eur": 0.0,
            "day_spent_eur": 0.0,
            "calls": 0,
            "blocked_calls": 0,
        }

    def _load_state(self) -> Dict[str, Any]:
        if self.state_file and os.path.exists(self.state_file):
            try:
                with open(self.state_file) as f:
                    return {**self._empty_state(), **json.load(f)}
            except (OSError, ValueError) as e:
                logger.error(f"Could not read budget state {self.state_file}: {e}")
        return self._empty_state()

    def _save_state(self) -> None:
        if not self.state_file:
            return
        tmp = f"{self.state_file}.tmp"
        try:
            with open(tmp, "w") as f:
                json.dump(self._state, f)
            os.replace(tmp, self.state_file)
        except OSError as e:
            logger.error(f"Could not write budget state {self.state_file}: {e}")

    def _roll_periods(self) -> None:
        """Reset counters when a new day / month starts."""
        now = self._now()
        month, day = now.strftime("%Y-%m"), now.strftime("%Y-%m-%d")
        if self._state["month"] != month:
            self._state.update(month=month, month_spent_eur=0.0, calls=0, blocked_calls=0)
        if self._state["day"] != day:
            self._state.update(day=day, day_spent_eur=0.0)

    # ----------------------------------------------------------------- policy

    def _block(self, scope: str, spent: float, limit: float, needed: float) -> BudgetExceededError:
        self._state["blocked_calls"] += 1
        self._save_state()
        logger.warning(
            f"Budget {scope} limit reached: spent {spent:.4f} EUR of {limit:.2f} EUR, "
            f"call needs up to {needed:.4f} EUR - blocked"
        )
        return BudgetExceededError(
            f"{scope.capitalize()} AI budget exhausted ({spent:.2f}/{limit:.2f} EUR). "
            "Calls are paused until the budget resets or the limit is raised.",
            scope=scope,
            spent_eur=spent,
            limit_eur=limit,
        )

    def authorize(self, model: str, input_tokens: int, max_tokens: int) -> BudgetDecision:
        """Decide whether an LLM call may run, and with which model/max_tokens.

        Raises BudgetExceededError when the call must not run.
        """
        if not self.enabled:
            cost = estimate_cost_eur(model, input_tokens, max_tokens)
            return BudgetDecision(model, max_tokens, cost, degraded=False)

        with self._lock:
            self._roll_periods()
            month_spent = self._state["month_spent_eur"]
            day_spent = self._state["day_spent_eur"]

            degraded = False
            if month_spent >= self.monthly_limit_eur * self.soft_limit_pct and model != self.fallback_model:
                logger.warning(
                    f"Budget soft limit reached ({month_spent:.2f}/{self.monthly_limit_eur:.2f} EUR): "
                    f"downgrading {model} -> {self.fallback_model}"
                )
                model = self.fallback_model
                max_tokens = min(max_tokens, self.fallback_max_tokens)
                degraded = True

            cost = estimate_cost_eur(model, input_tokens, max_tokens)

            if cost > self.per_request_limit_eur:
                raise self._block("per-request", cost, self.per_request_limit_eur, cost)
            if month_spent + cost > self.monthly_limit_eur:
                raise self._block("monthly", month_spent, self.monthly_limit_eur, cost)
            if day_spent + cost > self.daily_limit_eur:
                raise self._block("daily", day_spent, self.daily_limit_eur, cost)

            return BudgetDecision(model, max_tokens, cost, degraded)

    def record(self, model: str, input_tokens: int, output_tokens: int) -> float:
        """Record the real usage of a finished call (use the provider's usage numbers)."""
        cost = estimate_cost_eur(model, input_tokens, output_tokens)
        with self._lock:
            self._roll_periods()
            self._state["month_spent_eur"] += cost
            self._state["day_spent_eur"] += cost
            self._state["calls"] += 1
            self._save_state()
        return cost

    def status(self) -> Dict[str, Any]:
        with self._lock:
            self._roll_periods()
            month_spent = self._state["month_spent_eur"]
            day_spent = self._state["day_spent_eur"]
            if not self.enabled:
                mode = "disabled"
            elif month_spent >= self.monthly_limit_eur or day_spent >= self.daily_limit_eur:
                mode = "blocked"
            elif month_spent >= self.monthly_limit_eur * self.soft_limit_pct:
                mode = "degraded"
            else:
                mode = "normal"
            return {
                "mode": mode,
                "currency": "EUR",
                "month": self._state["month"],
                "month_spent": round(month_spent, 4),
                "month_limit": self.monthly_limit_eur,
                "month_remaining": round(max(0.0, self.monthly_limit_eur - month_spent), 4),
                "day_spent": round(day_spent, 4),
                "day_limit": self.daily_limit_eur,
                "per_request_limit": self.per_request_limit_eur,
                "soft_limit_at": round(self.monthly_limit_eur * self.soft_limit_pct, 2),
                "fallback_model": self.fallback_model,
                "calls": self._state["calls"],
                "blocked_calls": self._state["blocked_calls"],
            }


# Global budget guard instance
budget_guard = BudgetGuard()
