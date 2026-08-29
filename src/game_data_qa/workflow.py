"""End-to-end pipeline: ingest -> schema contracts -> referential integrity
-> business rules -> balance reconciliation -> statistical anomaly scan.

This is the shape of a real data-validation test suite: several
independent checks, each able to fail on its own, all run against the same
ingested dataset and rolled up into one report.
"""

from __future__ import annotations

from dataclasses import dataclass

from game_data_qa.anomaly import validate_no_statistical_outliers
from game_data_qa.business_rules import run_all_business_rules
from game_data_qa.contracts import ValidationReport, validate_records
from game_data_qa.contracts_gaming import (
    CATALOG_ITEM_CONTRACT,
    LEADERBOARD_CONTRACT,
    PLAYER_CONTRACT,
    PLAYER_INVENTORY_CONTRACT,
    TRANSACTION_CONTRACT,
)
from game_data_qa.ingestion import GameDataset, IngestionReport, load_game_dataset
from game_data_qa.reconciliation import validate_reconciliation
from game_data_qa.referential import check_foreign_key


@dataclass
class DataQAResult:
    ingestion: IngestionReport
    contract_report: ValidationReport
    referential_report: ValidationReport
    business_rules_report: ValidationReport
    reconciliation_report: ValidationReport
    anomaly_report: ValidationReport

    @property
    def overall(self) -> ValidationReport:
        merged = ValidationReport()
        for r in (
            self.contract_report,
            self.referential_report,
            self.business_rules_report,
            self.reconciliation_report,
            self.anomaly_report,
        ):
            merged.merge(r)
        return merged

    @property
    def succeeded(self) -> bool:
        return self.ingestion.is_valid and self.overall.is_valid


def _run_contract_checks(dataset: GameDataset) -> ValidationReport:
    report = ValidationReport()
    report.merge(validate_records(dataset.players, PLAYER_CONTRACT))
    report.merge(validate_records(dataset.transactions, TRANSACTION_CONTRACT))
    report.merge(validate_records(dataset.leaderboard, LEADERBOARD_CONTRACT))
    report.merge(validate_records(dataset.catalog, CATALOG_ITEM_CONTRACT))
    report.merge(validate_records(dataset.inventory, PLAYER_INVENTORY_CONTRACT))
    return report


def _run_referential_checks(dataset: GameDataset) -> ValidationReport:
    report = ValidationReport()
    report.merge(
        check_foreign_key(
            dataset.transactions, "transaction_id", "player_id",
            dataset.players, "player_id", "Transaction -> Player",
        )
    )
    report.merge(
        check_foreign_key(
            dataset.leaderboard, "player_id", "player_id",
            dataset.players, "player_id", "LeaderboardEntry -> Player",
        )
    )
    report.merge(
        check_foreign_key(
            dataset.inventory, "player_id", "player_id",
            dataset.players, "player_id", "PlayerInventoryEntry -> Player",
        )
    )
    report.merge(
        check_foreign_key(
            dataset.inventory, "player_id", "item_id",
            dataset.catalog, "item_id", "PlayerInventoryEntry -> CatalogItem",
        )
    )
    return report


def run_workflow(
    source_directory: str,
    starting_balance: int = 0,
    anomaly_z_threshold: float = 3.0,
) -> DataQAResult:
    """Run the full data-validation pipeline over `<source_directory>`'s
    five CSV tables. Aborts before any content check if ingestion itself
    fails (missing file, empty file, missing column, unparseable value).
    """
    dataset, ingestion_report = load_game_dataset(source_directory)

    if not ingestion_report.is_valid:
        empty = ValidationReport()
        return DataQAResult(ingestion_report, empty, empty, empty, empty, empty)

    contract_report = _run_contract_checks(dataset)
    referential_report = _run_referential_checks(dataset)
    business_rules_report = run_all_business_rules(dataset.transactions, starting_balance)
    reconciliation_report = validate_reconciliation(
        dataset.players, dataset.transactions, starting_balance
    )
    anomaly_report = validate_no_statistical_outliers(
        dataset.transactions,
        group_field="type",
        value_field="amount",
        key_field="transaction_id",
        z_threshold=anomaly_z_threshold,
    )

    return DataQAResult(
        ingestion=ingestion_report,
        contract_report=contract_report,
        referential_report=referential_report,
        business_rules_report=business_rules_report,
        reconciliation_report=reconciliation_report,
        anomaly_report=anomaly_report,
    )
