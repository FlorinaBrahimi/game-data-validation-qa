"""Real, unmocked tests for the gaming business-rule checks."""

from __future__ import annotations

from datetime import datetime

from game_data_qa.business_rules import (
    run_all_business_rules,
    validate_amount_sign_matches_type,
    validate_balance_never_negative,
    validate_no_duplicate_transaction_ids,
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


def test_no_duplicate_ids_passes_for_unique_ids():
    txns = [txn(transaction_id="t-1"), txn(transaction_id="t-2")]

    assert validate_no_duplicate_transaction_ids(txns).is_valid


def test_no_duplicate_ids_flags_repeated_id():
    txns = [txn(transaction_id="t-1"), txn(transaction_id="t-1")]

    report = validate_no_duplicate_transaction_ids(txns)

    assert not report.is_valid
    assert report.errors[0].check == "duplicate_transaction_id"


def test_amount_sign_passes_for_correct_signs():
    txns = [
        txn(type="EARN", amount=10),
        txn(type="SPEND", amount=-5),
        txn(type="REFUND", amount=3),
        txn(type="PURCHASE_IAP", amount=100),
    ]

    assert validate_amount_sign_matches_type(txns).is_valid


def test_amount_sign_flags_spend_with_positive_amount():
    report = validate_amount_sign_matches_type([txn(type="SPEND", amount=5)])

    assert not report.is_valid


def test_amount_sign_flags_earn_with_non_positive_amount():
    report = validate_amount_sign_matches_type([txn(type="EARN", amount=0)])

    assert not report.is_valid


def test_balance_never_negative_passes_for_valid_sequence():
    txns = [
        txn(transaction_id="t-1", amount=10, timestamp=datetime(2026, 1, 1)),
        txn(transaction_id="t-2", type="SPEND", amount=-5, timestamp=datetime(2026, 1, 2)),
    ]

    assert validate_balance_never_negative(txns).is_valid


def test_balance_never_negative_flags_overspend():
    txns = [
        txn(transaction_id="t-1", amount=10, timestamp=datetime(2026, 1, 1)),
        txn(transaction_id="t-2", type="SPEND", amount=-50, timestamp=datetime(2026, 1, 2)),
    ]

    report = validate_balance_never_negative(txns)

    assert not report.is_valid
    assert "t-2" in report.errors[0].message


def test_balance_never_negative_respects_chronological_order_not_list_order():
    # Listed out of order, but chronologically the SPEND happens after
    # enough EARN has accumulated -- must sort by timestamp, not by
    # list position.
    txns = [
        txn(transaction_id="t-2", type="SPEND", amount=-5, timestamp=datetime(2026, 1, 2)),
        txn(transaction_id="t-1", amount=10, timestamp=datetime(2026, 1, 1)),
    ]

    assert validate_balance_never_negative(txns).is_valid


def test_run_all_business_rules_reports_multiple_failure_types():
    txns = [
        txn(transaction_id="t-1", type="SPEND", amount=5),  # wrong sign
        txn(transaction_id="t-1", type="EARN", amount=10),  # duplicate id
    ]

    report = run_all_business_rules(txns)

    failing_checks = {i.check for i in report.errors}
    assert "duplicate_transaction_id" in failing_checks
    assert "amount_sign_matches_type" in failing_checks
