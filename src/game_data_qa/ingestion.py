"""CSV ingestion for the gaming dataset: five fixed tables (players,
transactions, leaderboard, catalog, inventory), each loaded from its own
CSV file in a source directory, with type coercion and pre-flight
screening (file exists, non-empty, parses, has every expected column).
"""

from __future__ import annotations

import csv
import os
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

INT_FIELDS_BY_TABLE = {
    "players": ("level", "soft_balance", "hard_balance"),
    "transactions": ("amount",),
    "leaderboard": ("score", "matches_played"),
    "catalog": ("base_price",),
    "inventory": ("quantity",),
}

DATETIME_FIELDS_BY_TABLE = {
    "players": ("created_at",),
    "transactions": ("timestamp",),
    "leaderboard": (),
    "catalog": (),
    "inventory": ("acquired_at",),
}

REQUIRED_COLUMNS_BY_TABLE = {
    "players": ("player_id", "username", "region", "level", "soft_balance", "hard_balance", "created_at"),
    "transactions": ("transaction_id", "player_id", "type", "currency", "amount", "timestamp"),
    "leaderboard": ("player_id", "season", "score", "matches_played"),
    "catalog": ("item_id", "item_name", "rarity", "base_price"),
    "inventory": ("player_id", "item_id", "quantity", "acquired_at"),
}


@dataclass
class IngestionIssue:
    table: str
    message: str


@dataclass
class IngestionReport:
    issues: list[IngestionIssue] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return len(self.issues) == 0


@dataclass
class GameDataset:
    players: list[dict] = field(default_factory=list)
    transactions: list[dict] = field(default_factory=list)
    leaderboard: list[dict] = field(default_factory=list)
    catalog: list[dict] = field(default_factory=list)
    inventory: list[dict] = field(default_factory=list)


def _coerce_row(row: dict, table: str) -> dict:
    coerced = dict(row)
    for field_name in INT_FIELDS_BY_TABLE.get(table, ()):
        if field_name in coerced and coerced[field_name] != "":
            coerced[field_name] = int(coerced[field_name])
    for field_name in DATETIME_FIELDS_BY_TABLE.get(table, ()):
        if field_name in coerced and coerced[field_name] != "":
            coerced[field_name] = datetime.fromisoformat(coerced[field_name])
    return coerced


def load_table(path: str, table: str, report: IngestionReport) -> list[dict]:
    if not os.path.exists(path):
        report.issues.append(IngestionIssue(table, f"'{path}' does not exist."))
        return []

    if os.path.getsize(path) == 0:
        report.issues.append(IngestionIssue(table, f"'{path}' is empty (0 bytes)."))
        return []

    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    missing_columns = set(REQUIRED_COLUMNS_BY_TABLE[table]) - set(reader.fieldnames or [])
    if missing_columns:
        report.issues.append(
            IngestionIssue(table, f"'{path}' is missing column(s): {sorted(missing_columns)}.")
        )
        return []

    try:
        return [_coerce_row(row, table) for row in rows]
    except ValueError as exc:
        report.issues.append(IngestionIssue(table, f"'{path}' has a value that failed to parse: {exc}"))
        return []


def load_game_dataset(directory: str) -> tuple[GameDataset, IngestionReport]:
    """Load all five tables from `<directory>/<table>.csv`."""
    report = IngestionReport()
    root = Path(directory)

    dataset = GameDataset(
        players=load_table(str(root / "players.csv"), "players", report),
        transactions=load_table(str(root / "transactions.csv"), "transactions", report),
        leaderboard=load_table(str(root / "leaderboard.csv"), "leaderboard", report),
        catalog=load_table(str(root / "catalog.csv"), "catalog", report),
        inventory=load_table(str(root / "inventory.csv"), "inventory", report),
    )
    return dataset, report
