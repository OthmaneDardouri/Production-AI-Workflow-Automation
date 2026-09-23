import math

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import budget as budget_module
from app.services.budget import BudgetGuard, estimate_cost_eur
from app.utils.errors import BudgetExceededError
from app.utils.retry import retry_with_backoff


def make_guard(tmp_path=None, **kwargs):
    defaults = dict(
        monthly_limit_eur=100.0,
        daily_limit_eur=100.0,
        per_request_limit_eur=5.0,
        soft_limit_pct=0.8,
        fallback_model="gpt-4o-mini",
        fallback_max_tokens=500,
        state_file=str(tmp_path / "budget.json") if tmp_path else "",
        enabled=True,
    )
    defaults.update(kwargs)
    return BudgetGuard(**defaults)


def spend(guard, eur):
    """Record roughly `eur` of spend on gpt-4-turbo output tokens (30 EUR / 1M)."""
    guard.record("gpt-4-turbo", 0, math.ceil(eur / 30 * 1_000_000))


def test_normal_mode_keeps_requested_model():
    guard = make_guard()
    decision = guard.authorize("gpt-4-turbo", 100, 2000)
    assert decision.model == "gpt-4-turbo"
    assert decision.max_tokens == 2000
    assert not decision.degraded
    assert guard.status()["mode"] == "normal"


def test_soft_limit_downgrades_to_fallback_model():
    guard = make_guard()
    spend(guard, 85)
    decision = guard.authorize("gpt-4-turbo", 100, 2000)
    assert decision.degraded
    assert decision.model == "gpt-4o-mini"
    assert decision.max_tokens == 500
    assert guard.status()["mode"] == "degraded"


def test_monthly_hard_limit_blocks():
    guard = make_guard()
    spend(guard, 100)
    with pytest.raises(BudgetExceededError) as exc:
        guard.authorize("gpt-4-turbo", 100, 2000)
    assert exc.value.scope == "monthly"
    status = guard.status()
    assert status["mode"] == "blocked"
    assert status["blocked_calls"] == 1


def test_call_that_would_cross_limit_is_blocked():
    guard = make_guard(soft_limit_pct=1.0)
    spend(guard, 99.99)
    # 2000 output tokens on gpt-4-turbo = 0.06 EUR -> would pass 100
    with pytest.raises(BudgetExceededError):
        guard.authorize("gpt-4-turbo", 0, 2000)


def test_daily_limit_blocks():
    guard = make_guard(daily_limit_eur=1.0)
    spend(guard, 1.0)
    with pytest.raises(BudgetExceededError) as exc:
        guard.authorize("gpt-4o-mini", 10, 10)
    assert exc.value.scope == "daily"


def test_per_request_limit_blocks_huge_call():
    guard = make_guard(per_request_limit_eur=0.10)
    with pytest.raises(BudgetExceededError) as exc:
        guard.authorize("gpt-4-turbo", 100_000, 4000)
    assert exc.value.scope == "per-request"


def test_unknown_model_is_priced_at_worst_case():
    assert estimate_cost_eur("some-new-model", 1000, 1000) == estimate_cost_eur(
        "gpt-4-turbo", 1000, 1000
    )


def test_spend_survives_restart(tmp_path):
    guard = make_guard(tmp_path)
    spend(guard, 42)
    reloaded = make_guard(tmp_path)
    assert reloaded.status()["month_spent"] == pytest.approx(42, abs=0.01)


def test_new_month_resets_spend(tmp_path):
    guard = make_guard(tmp_path)
    spend(guard, 100)
    guard._state["month"] = "2000-01"
    guard._state["day"] = "2000-01-01"
    assert guard.status()["month_spent"] == 0
    guard.authorize("gpt-4-turbo", 100, 2000)


def test_budget_error_is_not_retried():
    calls = []

    @retry_with_backoff(max_retries=3, delay_ms=1)
    def blocked():
        calls.append(1)
        raise BudgetExceededError("no money", "monthly", 100, 100)

    with pytest.raises(BudgetExceededError):
        blocked()
    assert len(calls) == 1


def test_api_returns_402_when_budget_exhausted(monkeypatch):
    guard = make_guard()
    spend(guard, 100)
    monkeypatch.setattr(budget_module, "budget_guard", guard)
    monkeypatch.setattr("app.workflows.ai_workflow.budget_guard", guard)
    monkeypatch.setattr("app.main.budget_guard", guard)

    client = TestClient(app)
    response = client.post(
        "/api/v1/workflows/execute",
        json={"workflow_id": "budget_test", "input_data": {"text": "hello"}},
    )
    assert response.status_code == 402
    assert response.json()["detail"]["error"] == "budget_exceeded"

    status = client.get("/api/v1/budget").json()
    assert status["mode"] == "blocked"
    assert status["month_limit"] == 100.0
