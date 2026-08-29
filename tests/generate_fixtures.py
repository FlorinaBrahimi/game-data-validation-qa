#!/usr/bin/env python3
"""Deterministically generates the clean/dirty fixture CSV datasets used by
test_workflow.py.

The clean dataset is built to be genuinely self-consistent (every balance
reconciles exactly, no negative balances, every foreign key resolves, no
statistical outliers) by *construction* -- transactions are generated and
replayed to produce each player's final balance, rather than the balance
being picked independently and hoped to match. The dirty dataset starts
from the clean one and plants exactly one instance of each defect this
project's validators are meant to catch, so the workflow test can assert
on specific, known findings rather than "something, somewhere, failed".

Run with: python3 tests/generate_fixtures.py
"""

from __future__ import annotations

import csv
import random
import shutil
from datetime import datetime, timedelta
from pathlib import Path

FIXTURES_DIR = Path(__file__).parent / "fixtures"
CLEAN_DIR = FIXTURES_DIR / "clean"
DIRTY_DIR = FIXTURES_DIR / "dirty"

REGIONS = ("NA", "EU", "APAC", "LATAM")
RARITIES = ("COMMON", "RARE", "EPIC", "LEGENDARY")


def generate_clean_dataset(seed: int = 42, num_players: int = 12):
    rng = random.Random(seed)
    base_time = datetime(2026, 1, 1)

    players = []
    transactions = []
    leaderboard = []
    inventory = []

    catalog = [
        {"item_id": f"i-{i}", "item_name": f"Item {i}", "rarity": RARITIES[i % 4], "base_price": 50 * (i + 1)}
        for i in range(1, 9)
    ]

    tx_counter = 1
    for p in range(1, num_players + 1):
        player_id = f"p-{p}"
        balances = {"SOFT": 0, "HARD": 0}
        num_txns = rng.randint(8, 14)
        t = base_time + timedelta(days=p)

        for _ in range(num_txns):
            currency = rng.choice(("SOFT", "HARD"))
            # Weighted toward EARN so SPEND usually has room; occasional
            # PURCHASE_IAP/REFUND too.
            tx_type = rng.choices(
                ("EARN", "SPEND", "PURCHASE_IAP", "REFUND"), weights=(50, 35, 10, 5)
            )[0]

            if tx_type == "EARN":
                amount = rng.randint(10, 200)
            elif tx_type == "PURCHASE_IAP":
                amount = rng.randint(100, 1000)
            elif tx_type == "REFUND":
                amount = rng.randint(5, 100)
            else:  # SPEND -- never more than the current balance
                max_spend = min(balances[currency], 150)
                if max_spend <= 0:
                    continue  # nothing to spend; skip this iteration
                amount = -rng.randint(1, max_spend)

            balances[currency] += amount
            t += timedelta(hours=rng.randint(1, 48))
            transactions.append(
                {
                    "transaction_id": f"t-{tx_counter}",
                    "player_id": player_id,
                    "type": tx_type,
                    "currency": currency,
                    "amount": amount,
                    "timestamp": t.isoformat(),
                }
            )
            tx_counter += 1

        players.append(
            {
                "player_id": player_id,
                "username": f"player{p}",
                "region": REGIONS[p % len(REGIONS)],
                "level": rng.randint(1, 80),
                "soft_balance": balances["SOFT"],
                "hard_balance": balances["HARD"],
                "created_at": base_time.isoformat(),
            }
        )

        matches = rng.randint(5, 50)
        leaderboard.append(
            {
                "player_id": player_id,
                "season": "S1",
                "score": matches * rng.randint(10, 30),
                "matches_played": matches,
            }
        )

        for _ in range(rng.randint(1, 4)):
            item = rng.choice(catalog)
            inventory.append(
                {
                    "player_id": player_id,
                    "item_id": item["item_id"],
                    "quantity": rng.randint(1, 5),
                    "acquired_at": (base_time + timedelta(days=p)).isoformat(),
                }
            )

    return {
        "players": players,
        "transactions": transactions,
        "leaderboard": leaderboard,
        "catalog": catalog,
        "inventory": inventory,
    }


def write_dataset(dataset: dict, directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    columns = {
        "players": ("player_id", "username", "region", "level", "soft_balance", "hard_balance", "created_at"),
        "transactions": ("transaction_id", "player_id", "type", "currency", "amount", "timestamp"),
        "leaderboard": ("player_id", "season", "score", "matches_played"),
        "catalog": ("item_id", "item_name", "rarity", "base_price"),
        "inventory": ("player_id", "item_id", "quantity", "acquired_at"),
    }
    for table, rows in dataset.items():
        path = directory / f"{table}.csv"
        with open(path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=columns[table])
            writer.writeheader()
            writer.writerows(rows)


def make_dirty_dataset(clean: dict) -> dict:
    import copy

    dirty = copy.deepcopy(clean)

    # 1. Duplicate transaction_id.
    dirty["transactions"].append(dict(dirty["transactions"][0]))

    # 2. Referential integrity: inventory entry pointing at a nonexistent item.
    dirty["inventory"].append(
        {"player_id": "p-1", "item_id": "i-999", "quantity": 1, "acquired_at": "2026-01-02T00:00:00"}
    )

    # 3. Referential integrity: leaderboard entry pointing at a nonexistent player.
    dirty["leaderboard"].append({"player_id": "p-999", "season": "S1", "score": 100, "matches_played": 10})

    # 4. Reconciliation mismatch: bump one player's declared balance with no matching transaction.
    dirty["players"][1] = dict(dirty["players"][1])
    dirty["players"][1]["soft_balance"] += 5000

    # 5. Negative balance: a SPEND far larger than the player's balance.
    p3_id = dirty["players"][2]["player_id"]
    dirty["transactions"].append(
        {
            "transaction_id": "t-dirty-negative",
            "player_id": p3_id,
            "type": "SPEND",
            "currency": "SOFT",
            "amount": -999999,
            "timestamp": "2026-06-01T00:00:00",
        }
    )

    # 6. Wrong sign: a SPEND with a positive amount.
    dirty["transactions"].append(
        {
            "transaction_id": "t-dirty-sign",
            "player_id": dirty["players"][3]["player_id"],
            "type": "SPEND",
            "currency": "SOFT",
            "amount": 50,
            "timestamp": "2026-06-01T00:00:00",
        }
    )

    # 7. Schema violation: invalid region enum value.
    dirty["players"][4] = dict(dirty["players"][4])
    dirty["players"][4]["region"] = "MOON"

    # 8. Statistical outlier: a wildly large EARN amount.
    dirty["transactions"].append(
        {
            "transaction_id": "t-dirty-outlier",
            "player_id": dirty["players"][5]["player_id"],
            "type": "EARN",
            "currency": "SOFT",
            "amount": 500_000,
            "timestamp": "2026-06-01T00:00:00",
        }
    )

    return dirty


def main() -> None:
    if CLEAN_DIR.exists():
        shutil.rmtree(CLEAN_DIR)
    if DIRTY_DIR.exists():
        shutil.rmtree(DIRTY_DIR)

    clean = generate_clean_dataset()
    write_dataset(clean, CLEAN_DIR)

    dirty = make_dirty_dataset(clean)
    write_dataset(dirty, DIRTY_DIR)

    print(f"Wrote clean fixtures to {CLEAN_DIR}")
    print(f"Wrote dirty fixtures to {DIRTY_DIR}")


if __name__ == "__main__":
    main()
