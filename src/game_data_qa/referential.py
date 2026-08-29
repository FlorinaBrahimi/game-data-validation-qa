"""Referential integrity checks: does every foreign key in a child table
actually resolve to a row in its parent table. A generic engine, applied
to the gaming dataset's actual relationships in workflow.py.
"""

from __future__ import annotations

from typing import Sequence

from game_data_qa.contracts import ValidationReport


def check_foreign_key(
    child_records: Sequence[dict],
    child_key_field: str,
    child_fk_field: str,
    parent_records: Sequence[dict],
    parent_key_field: str,
    relationship_name: str,
) -> ValidationReport:
    """Flag every child record whose foreign key doesn't match any parent
    record's key.
    """
    report = ValidationReport()
    parent_keys = {p[parent_key_field] for p in parent_records}

    for child in child_records:
        fk_value = child.get(child_fk_field)
        if fk_value not in parent_keys:
            child_key = child.get(child_key_field, "<unknown>")
            report.add(
                "referential_integrity",
                f"{relationship_name}: record '{child_key}' has "
                f"{child_fk_field}={fk_value!r}, which does not match any "
                f"{parent_key_field} in the parent table.",
            )
    return report


def check_orphaned_parents(
    parent_records: Sequence[dict],
    parent_key_field: str,
    child_records: Sequence[dict],
    child_fk_field: str,
    relationship_name: str,
) -> ValidationReport:
    """Flag parent records with no matching child at all -- a softer,
    warning-level signal (e.g. a player with zero transactions might be
    legitimate, but is worth surfacing rather than assuming).
    """
    report = ValidationReport()
    child_fks = {c.get(child_fk_field) for c in child_records}

    for parent in parent_records:
        parent_key = parent[parent_key_field]
        if parent_key not in child_fks:
            report.add(
                "orphaned_parent",
                f"{relationship_name}: parent '{parent_key}' has no "
                "matching child records.",
                severity="warning",
            )
    return report
