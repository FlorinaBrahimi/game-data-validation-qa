"""Real, unmocked tests for CSV ingestion, type coercion, and screening."""

from __future__ import annotations

import csv

from game_data_qa.ingestion import load_game_dataset, load_table, IngestionReport


def write_csv(path, fieldnames, rows) -> None:
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def test_load_table_coerces_int_and_datetime_fields(tmp_path):
    path = tmp_path / "players.csv"
    write_csv(
        path,
        ["player_id", "username", "region", "level", "soft_balance", "hard_balance", "created_at"],
        [{"player_id": "p-1", "username": "u", "region": "NA", "level": "5", "soft_balance": "100", "hard_balance": "0", "created_at": "2026-01-01T00:00:00"}],
    )
    report = IngestionReport()

    rows = load_table(str(path), "players", report)

    assert report.is_valid
    assert rows[0]["level"] == 5
    assert isinstance(rows[0]["level"], int)
    assert rows[0]["created_at"].isoformat() == "2026-01-01T00:00:00"


def test_load_table_flags_missing_file(tmp_path):
    report = IngestionReport()

    rows = load_table(str(tmp_path / "ghost.csv"), "players", report)

    assert rows == []
    assert not report.is_valid
    assert "does not exist" in report.issues[0].message


def test_load_table_flags_empty_file(tmp_path):
    path = tmp_path / "players.csv"
    path.write_text("")
    report = IngestionReport()

    rows = load_table(str(path), "players", report)

    assert rows == []
    assert not report.is_valid
    assert "empty" in report.issues[0].message


def test_load_table_flags_missing_column(tmp_path):
    path = tmp_path / "players.csv"
    write_csv(path, ["player_id", "username"], [{"player_id": "p-1", "username": "u"}])
    report = IngestionReport()

    rows = load_table(str(path), "players", report)

    assert rows == []
    assert not report.is_valid
    assert "missing column" in report.issues[0].message


def test_load_table_flags_unparseable_value(tmp_path):
    path = tmp_path / "players.csv"
    write_csv(
        path,
        ["player_id", "username", "region", "level", "soft_balance", "hard_balance", "created_at"],
        [{"player_id": "p-1", "username": "u", "region": "NA", "level": "not-a-number", "soft_balance": "0", "hard_balance": "0", "created_at": "2026-01-01T00:00:00"}],
    )
    report = IngestionReport()

    rows = load_table(str(path), "players", report)

    assert rows == []
    assert not report.is_valid
    assert "failed to parse" in report.issues[0].message


def test_load_game_dataset_loads_all_five_tables(tmp_path):
    write_csv(tmp_path / "players.csv", ["player_id", "username", "region", "level", "soft_balance", "hard_balance", "created_at"],
              [{"player_id": "p-1", "username": "u", "region": "NA", "level": "1", "soft_balance": "0", "hard_balance": "0", "created_at": "2026-01-01T00:00:00"}])
    write_csv(tmp_path / "transactions.csv", ["transaction_id", "player_id", "type", "currency", "amount", "timestamp"],
              [{"transaction_id": "t-1", "player_id": "p-1", "type": "EARN", "currency": "SOFT", "amount": "10", "timestamp": "2026-01-01T00:00:00"}])
    write_csv(tmp_path / "leaderboard.csv", ["player_id", "season", "score", "matches_played"],
              [{"player_id": "p-1", "season": "S1", "score": "10", "matches_played": "1"}])
    write_csv(tmp_path / "catalog.csv", ["item_id", "item_name", "rarity", "base_price"],
              [{"item_id": "i-1", "item_name": "Sword", "rarity": "RARE", "base_price": "100"}])
    write_csv(tmp_path / "inventory.csv", ["player_id", "item_id", "quantity", "acquired_at"],
              [{"player_id": "p-1", "item_id": "i-1", "quantity": "1", "acquired_at": "2026-01-01T00:00:00"}])

    dataset, report = load_game_dataset(str(tmp_path))

    assert report.is_valid
    assert len(dataset.players) == 1
    assert len(dataset.transactions) == 1
    assert len(dataset.leaderboard) == 1
    assert len(dataset.catalog) == 1
    assert len(dataset.inventory) == 1
