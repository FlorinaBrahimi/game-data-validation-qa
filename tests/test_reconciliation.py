"""Real, unmocked tests for balance reconciliation."""

from __future__ import annotations

from datetime import datetime

from game_data_qa.reconciliation import (
    compute_balance_from_transactions,
    reconcile_player_balances,
    validate_reconciliation,
)


def txn(**overrides):
    base = {
        "transaction_id": "t-1",
        "player_id": "p-1",
        "type": "EARN",
        "currency": "SOFT",
        "amount": 10,
        "timestamp": datetime(2026, 1, 1),
    }
    base.update(overrides)
    return base


def player(**overrides):
    base = {
        "player_id": "p-1",
        "username": "u",
        "region": "NA",
        "level": 1,
        "soft_balance": 0,
        "hard_balance": 0,
        "created_at": datetime(2026, 1, 1),
    }
    base.update(overrides)
    return base


def test_compute_balance_sums_only_matching_player_and_currency():
    txns = [
        txn(player_id="p-1", currency="SOFT", amount=10),
        txn(player_id="p-1", currency="HARD", amount=100),  # different currency
        txn(player_id="p-2", currency="SOFT", amount=999),  # different player
        txn(player_id="p-1", currency="SOFT", amount=-3),
    ]

    assert compute_balance_from_transactions(txns, "p-1", "SOFT") == 7


def test_reconcile_player_balances_returns_one_result_per_player_and_currency():
    players = [player(player_id="p-1")]
    txns = [txn(player_id="p-1", currency="SOFT", amount=10)]

    results = reconcile_player_balances(players, txns)

    currencies = {r.currency for r in results}
    assert currencies == {"SOFT", "HARD"}


def test_validate_reconciliation_passes_when_balances_match():
    players = [player(player_id="p-1", soft_balance=10, hard_balance=0)]
    txns = [txn(player_id="p-1", currency="SOFT", amount=10)]

    assert validate_reconciliation(players, txns).is_valid


def test_validate_reconciliation_flags_mismatch():
    players = [player(player_id="p-1", soft_balance=999, hard_balance=0)]  # wrong
    txns = [txn(player_id="p-1", currency="SOFT", amount=10)]

    report = validate_reconciliation(players, txns)

    assert not report.is_valid
    assert report.errors[0].check == "balance_reconciliation"
    assert "999" in report.errors[0].message
