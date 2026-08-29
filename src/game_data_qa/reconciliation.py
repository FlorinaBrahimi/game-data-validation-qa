"""Balance reconciliation: does the sum of a player's transaction ledger
actually add up to their reported account balance. The single most common
real-world data QA task in any system with both an event/transaction log
and a materialized current-state table (accounts, wallets, inventories) --
the two are supposed to agree, and drift between them usually means a
double-processed event, a dropped event, or a race condition in whatever
updates the balance.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from game_data_qa.contracts import ValidationReport


@dataclass(frozen=True)
class ReconciliationResult:
    player_id: str
    currency: str
    reported_balance: int
    computed_balance: int

    @property
    def difference(self) -> int:
        return self.reported_balance - self.computed_balance

    @property
    def matches(self) -> bool:
        return self.difference == 0


def compute_balance_from_transactions(
    transactions: Sequence[dict], player_id: str, currency: str, starting_balance: int = 0
) -> int:
    return starting_balance + sum(
        t["amount"]
        for t in transactions
        if t["player_id"] == player_id and t["currency"] == currency
    )


def reconcile_player_balances(
    players: Sequence[dict], transactions: Sequence[dict], starting_balance: int = 0
) -> list[ReconciliationResult]:
    """One ReconciliationResult per (player, currency) combination."""
    results = []
    balance_field_by_currency = {"SOFT": "soft_balance", "HARD": "hard_balance"}

    for player in players:
        for currency, balance_field in balance_field_by_currency.items():
            computed = compute_balance_from_transactions(
                transactions, player["player_id"], currency, starting_balance
            )
            results.append(
                ReconciliationResult(
                    player_id=player["player_id"],
                    currency=currency,
                    reported_balance=player[balance_field],
                    computed_balance=computed,
                )
            )
    return results


def validate_reconciliation(
    players: Sequence[dict], transactions: Sequence[dict], starting_balance: int = 0
) -> ValidationReport:
    report = ValidationReport()
    for result in reconcile_player_balances(players, transactions, starting_balance):
        if not result.matches:
            report.add(
                "balance_reconciliation",
                f"Player '{result.player_id}' {result.currency} balance "
                f"mismatch: reported {result.reported_balance}, computed "
                f"{result.computed_balance} from transactions "
                f"(difference {result.difference:+d}).",
            )
    return report
