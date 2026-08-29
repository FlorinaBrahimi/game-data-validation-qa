"""Schema contracts for the gaming dataset this project validates: a
mobile/PC game's player accounts, virtual-currency transaction ledger,
seasonal leaderboard, item catalog, and per-player inventory.
"""

from __future__ import annotations

from game_data_qa.contracts import FieldSpec, RecordContract

TRANSACTION_TYPES = ("EARN", "SPEND", "PURCHASE_IAP", "REFUND")
CURRENCIES = ("SOFT", "HARD")  # in-game currencies: "coins" and "gems"
REGIONS = ("NA", "EU", "APAC", "LATAM")
RARITIES = ("COMMON", "RARE", "EPIC", "LEGENDARY")

PLAYER_CONTRACT = RecordContract(
    record_type="Player",
    key_field="player_id",
    fields=(
        FieldSpec("player_id", "string", required=True, pattern=r"^p-\d+$"),
        FieldSpec("username", "string", required=True),
        FieldSpec("region", "string", required=True, enum=REGIONS),
        FieldSpec("level", "int", required=True, min_value=1, max_value=999),
        FieldSpec("soft_balance", "int", required=True, min_value=0),
        FieldSpec("hard_balance", "int", required=True, min_value=0),
        FieldSpec("created_at", "datetime", required=True),
    ),
)

TRANSACTION_CONTRACT = RecordContract(
    record_type="Transaction",
    key_field="transaction_id",
    fields=(
        FieldSpec("transaction_id", "string", required=True, pattern=r"^t-\d+$"),
        FieldSpec("player_id", "string", required=True, pattern=r"^p-\d+$"),
        FieldSpec("type", "string", required=True, enum=TRANSACTION_TYPES),
        FieldSpec("currency", "string", required=True, enum=CURRENCIES),
        FieldSpec("amount", "int", required=True),
        FieldSpec("timestamp", "datetime", required=True),
    ),
)

LEADERBOARD_CONTRACT = RecordContract(
    record_type="LeaderboardEntry",
    key_field="player_id",
    fields=(
        FieldSpec("player_id", "string", required=True, pattern=r"^p-\d+$"),
        FieldSpec("season", "string", required=True, pattern=r"^S\d+$"),
        FieldSpec("score", "int", required=True, min_value=0),
        FieldSpec("matches_played", "int", required=True, min_value=0),
    ),
)

CATALOG_ITEM_CONTRACT = RecordContract(
    record_type="CatalogItem",
    key_field="item_id",
    fields=(
        FieldSpec("item_id", "string", required=True, pattern=r"^i-\d+$"),
        FieldSpec("item_name", "string", required=True),
        FieldSpec("rarity", "string", required=True, enum=RARITIES),
        FieldSpec("base_price", "int", required=True, min_value=0),
    ),
)

PLAYER_INVENTORY_CONTRACT = RecordContract(
    record_type="PlayerInventoryEntry",
    key_field="player_id",
    fields=(
        FieldSpec("player_id", "string", required=True, pattern=r"^p-\d+$"),
        FieldSpec("item_id", "string", required=True, pattern=r"^i-\d+$"),
        FieldSpec("quantity", "int", required=True, min_value=0),
        FieldSpec("acquired_at", "datetime", required=True),
    ),
)
