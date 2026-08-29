"""A small, generic schema-contract engine: declare what a record type is
supposed to look like (required fields, types, ranges, enums, patterns),
then validate real records against it.

This is deliberately hand-built rather than delegated to a library like
Pydantic or Great Expectations -- the point of this repo is to show the
kind of validation *engine* a data QA/test engineer builds and reasons
about, not just a call into someone else's schema validator. It's also
small and dependency-free, which keeps it trivially unit-testable.

Domain-specific contracts (Player, Transaction, etc.) live in
`contracts_gaming.py`; this module only knows about fields, types, and
constraints in the abstract.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Sequence


@dataclass
class ValidationIssue:
    check: str
    message: str
    severity: str = "error"  # "error" | "warning"


@dataclass
class ValidationReport:
    issues: list[ValidationIssue] = field(default_factory=list)

    def add(self, check: str, message: str, severity: str = "error") -> None:
        self.issues.append(ValidationIssue(check, message, severity))

    @property
    def errors(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == "error"]

    @property
    def warnings(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == "warning"]

    @property
    def is_valid(self) -> bool:
        return len(self.errors) == 0

    def merge(self, other: "ValidationReport") -> None:
        self.issues.extend(other.issues)


_TYPE_MAP = {
    "string": str,
    "int": int,
    "float": (int, float),
    "bool": bool,
    "datetime": datetime,
}


@dataclass(frozen=True)
class FieldSpec:
    """One field's contract within a record type."""

    name: str
    type: str  # one of _TYPE_MAP's keys
    required: bool = True
    nullable: bool = False
    enum: tuple[Any, ...] | None = None
    min_value: float | None = None
    max_value: float | None = None
    pattern: str | None = None

    def __post_init__(self) -> None:
        if self.type not in _TYPE_MAP:
            raise ValueError(
                f"FieldSpec '{self.name}' has unknown type {self.type!r}; "
                f"expected one of {sorted(_TYPE_MAP)}."
            )


@dataclass(frozen=True)
class RecordContract:
    """The full schema contract for one record type."""

    record_type: str
    fields: tuple[FieldSpec, ...]
    key_field: str  # the field used to identify a record in error messages

    def field_names(self) -> set[str]:
        return {f.name for f in self.fields}


def validate_record(record: dict, contract: RecordContract) -> ValidationReport:
    """Validate a single record (a plain dict) against a RecordContract."""
    report = ValidationReport()
    record_key = record.get(contract.key_field, "<unknown>")

    known_fields = contract.field_names()
    unexpected = set(record.keys()) - known_fields
    if unexpected:
        report.add(
            "unexpected_fields",
            f"{contract.record_type} '{record_key}' has field(s) not in "
            f"the contract: {sorted(unexpected)}.",
            severity="warning",
        )

    for spec in contract.fields:
        _validate_field(record, record_key, contract.record_type, spec, report)

    return report


def _validate_field(
    record: dict,
    record_key: Any,
    record_type: str,
    spec: FieldSpec,
    report: ValidationReport,
) -> None:
    present = spec.name in record
    value = record.get(spec.name)

    if not present or value is None:
        if spec.required and not (present and value is None and spec.nullable):
            report.add(
                "required_field",
                f"{record_type} '{record_key}' is missing required field "
                f"'{spec.name}'.",
            )
        return

    expected_types = _TYPE_MAP[spec.type]
    # bool is a subclass of int in Python -- exclude it explicitly when the
    # field isn't declared as bool, so a stray True/False doesn't pass an
    # int/float check.
    if spec.type in ("int", "float") and isinstance(value, bool):
        report.add(
            "field_type",
            f"{record_type} '{record_key}' field '{spec.name}' is a bool, "
            f"expected {spec.type}.",
        )
        return

    if not isinstance(value, expected_types):
        report.add(
            "field_type",
            f"{record_type} '{record_key}' field '{spec.name}' has type "
            f"{type(value).__name__}, expected {spec.type}.",
        )
        return

    if spec.enum is not None and value not in spec.enum:
        report.add(
            "field_enum",
            f"{record_type} '{record_key}' field '{spec.name}' has value "
            f"{value!r}, not in allowed set {spec.enum}.",
        )

    if spec.min_value is not None and value < spec.min_value:
        report.add(
            "field_range",
            f"{record_type} '{record_key}' field '{spec.name}' value "
            f"{value} is below the minimum {spec.min_value}.",
        )

    if spec.max_value is not None and value > spec.max_value:
        report.add(
            "field_range",
            f"{record_type} '{record_key}' field '{spec.name}' value "
            f"{value} exceeds the maximum {spec.max_value}.",
        )

    if spec.pattern is not None and isinstance(value, str):
        if not re.match(spec.pattern, value):
            report.add(
                "field_pattern",
                f"{record_type} '{record_key}' field '{spec.name}' value "
                f"{value!r} does not match pattern {spec.pattern!r}.",
            )


def validate_records(records: Sequence[dict], contract: RecordContract) -> ValidationReport:
    """Validate a batch of records, merging every record's issues."""
    report = ValidationReport()
    for record in records:
        report.merge(validate_record(record, contract))
    return report
