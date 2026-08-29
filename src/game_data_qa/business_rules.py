"""Gaming-domain business rules that a generic schema contract can't
express: sign conventions, uniqueness, and the "balance never goes
negative when replayed in order" invariant.

Transaction amounts are signed deltas: EARN/REFUND/PURCHASE_IAP are
positive (money/currency flowing to the player), SPEND is negative
(currency flowing out). `balance_after = balance_before + amount` for
every transaction, in chronological order -- that convention is what lets
reconciliation.py and the negative-balance check below both work off the
same simple arithmetic.
"""

from __future__ import annotations

from typing import Sequence

from game_data_qa.contracts import ValidationReport

POSITIVE_AMOUNT_TYPES = ("EARN", "REFUND", "PURCHASE_IAP")
NEGATIVE_AMOUNT_TYPES = ("SPEND",)


def validate_no_duplicate_transaction_ids(transactions: Sequence[dict]) -> ValidationReport:
    report = ValidationReport()
    seen: dict[str, int] = {}
    for i, t in enumerate(transactions):
        tid = t["transaction_id"]
        if tid in seen:
            report.add(
                "duplicate_transaction_id",
                f"transaction_id '{tid}' appears more than once (rows "
                f"{seen[tid]} and {i}).",
            )
        else:
            seen[tid] = i
    return report


def validate_amount_sign_matches_type(transactions: Sequence[dict]) -> ValidationReport:
    report = ValidationReport()
    for t in transactions:
        tx_type, amount, tid = t["type"], t["amount"], t["transaction_id"]
        if tx_type in POSITIVE_AMOUNT_TYPES and amount <= 0:
            report.add(
                "amount_sign_matches_type",
                f"Transaction '{tid}' is type {tx_type} but has a "
                f"non-positive amount ({amount}); expected > 0.",
            )
        elif tx_type in NEGATIVE_AMOUNT_TYPES and amount >= 0:
            report.add(
                "amount_sign_matches_type",
                f"Transaction '{tid}' is type {tx_type} but has a "
                f"non-negative amount ({amount}); expected < 0.",
            )
    return report


def validate_balance_never_negative(
    transactions: Sequence[dict], starting_balance: int = 0
) -> ValidationReport:
    """Replay each player's transactions in chronological order and flag
    the first point, if any, where their running balance would go
    negative -- the core "did we let someone spend currency they didn't
    have" check.
    """
    report = ValidationReport()
    by_player: dict[str, list[dict]] = {}
    for t in transactions:
        by_player.setdefault(t["player_id"], []).append(t)

    for player_id, player_txns in by_player.items():
        ordered = sorted(player_txns, key=lambda t: t["timestamp"])
        balance = starting_balance
        for t in ordered:
            balance += t["amount"]
            if balance < 0:
                report.add(
                    "balance_never_negative",
                    f"Player '{player_id}' balance goes negative "
                    f"({balance}) after transaction '{t['transaction_id']}' "
                    f"at {t['timestamp']}.",
                )
                break
    return report


def run_all_business_rules(
    transactions: Sequence[dict], starting_balance: int = 0
) -> ValidationReport:
    report = ValidationReport()
    report.merge(validate_no_duplicate_transaction_ids(transactions))
    report.merge(validate_amount_sign_matches_type(transactions))
    report.merge(validate_balance_never_negative(transactions, starting_balance))
    return report
