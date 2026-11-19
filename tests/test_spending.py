"""The spending ledger and the monthly cap."""

from __future__ import annotations

from datetime import datetime

import pytest

from rudcon import settings_store, spending
from rudcon.db import session_scope

NOW = datetime(2026, 11, 19, 12, 0)


@pytest.fixture(autouse=True)
def _database(migrated):
    yield


def _call(db, cost, *, at=NOW, ok=True):
    return spending.record_call(
        db, task="adapt", model="test/model", provider="openrouter", cost_usd=cost, at=at, ok=ok
    )


def test_an_empty_ledger_has_spent_nothing():
    with session_scope() as db:
        spend = spending.month_spend(db, NOW)
    assert spend.total_usd == 0
    assert spend.calls == 0
    assert not spend.reached


def test_the_month_adds_up_this_months_calls_only():
    with session_scope() as db:
        _call(db, 1.25)
        _call(db, 0.75)
        _call(db, 9.0, at=datetime(2026, 10, 31, 23, 59))  # last month
        spend = spending.month_spend(db, NOW)
    assert spend.total_usd == pytest.approx(2.0)
    assert spend.calls == 2


def test_the_cap_defaults_to_the_env_setting(monkeypatch):
    monkeypatch.setenv("RUDCON_SPENDING_CAP_USD", "7.5")
    from rudcon.config import get_settings

    get_settings.cache_clear()
    with session_scope() as db:
        assert spending.cap_usd(db) == 7.5


def test_a_cap_set_in_rudcon_wins_over_the_env_setting():
    with session_scope() as db:
        settings_store.put(db, spending.CAP_KEY, 3.0)
    with session_scope() as db:
        assert spending.cap_usd(db) == 3.0


def test_calls_are_allowed_below_the_cap():
    with session_scope() as db:
        settings_store.put(db, spending.CAP_KEY, 5.0)
        _call(db, 4.99)
        spending.ensure_within_cap(db, NOW)  # does not raise


def test_calls_are_refused_once_the_cap_is_reached_with_a_way_to_raise_it():
    with session_scope() as db:
        settings_store.put(db, spending.CAP_KEY, 5.0)
        _call(db, 5.0)
        with pytest.raises(spending.SpendingCapReached) as refused:
            spending.ensure_within_cap(db, NOW)
    error = refused.value.body()["error"]
    assert error["code"] == "cap_reached"
    assert "$5.00" in error["message"]
    assert error["action"] == {"label": "Open Models", "to": "/models"}
    assert error["retry"] is False


def test_a_new_month_starts_from_nothing():
    with session_scope() as db:
        settings_store.put(db, spending.CAP_KEY, 5.0)
        _call(db, 5.0, at=datetime(2026, 10, 15))
        spending.ensure_within_cap(db, NOW)  # October's spending does not count in November


def test_a_call_without_a_reported_cost_is_priced_from_the_catalogue():
    with session_scope() as db:
        call = spending.record_call(
            db,
            task="chat",
            model="test/model",
            provider="openrouter",
            input_tokens=1_000_000,
            output_tokens=500_000,
            price_in_per_mtok=0.10,
            price_out_per_mtok=0.40,
        )
    assert call.cost_usd == pytest.approx(0.30)


def test_successful_calls_of_unknown_cost_are_counted_so_the_total_is_known_to_be_low():
    with session_scope() as db:
        _call(db, None)
        _call(db, None, ok=False)  # a failed call cost nothing
        spend = spending.month_spend(db, NOW)
    assert spend.calls_without_cost == 1
