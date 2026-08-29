"""Real, unmocked tests for the generic schema-contract engine."""

from __future__ import annotations

from datetime import datetime

import pytest

from game_data_qa.contracts import FieldSpec, RecordContract, validate_record, validate_records

CONTRACT = RecordContract(
    record_type="Widget",
    key_field="id",
    fields=(
        FieldSpec("id", "string", required=True, pattern=r"^w-\d+$"),
        FieldSpec("count", "int", required=True, min_value=0, max_value=100),
        FieldSpec("status", "string", required=True, enum=("ON", "OFF")),
        FieldSpec("note", "string", required=False, nullable=True),
        FieldSpec("created", "datetime", required=True),
    ),
)


def valid_record(**overrides) -> dict:
    base = {
        "id": "w-1",
        "count": 5,
        "status": "ON",
        "note": None,
        "created": datetime(2026, 1, 1),
    }
    base.update(overrides)
    return base


def test_valid_record_passes():
    report = validate_record(valid_record(), CONTRACT)

    assert report.is_valid


def test_missing_required_field_is_flagged():
    record = valid_record()
    del record["count"]

    report = validate_record(record, CONTRACT)

    assert not report.is_valid
    assert report.errors[0].check == "required_field"


def test_optional_nullable_field_can_be_absent():
    record = valid_record()
    del record["note"]

    assert validate_record(record, CONTRACT).is_valid


def test_wrong_type_is_flagged():
    report = validate_record(valid_record(count="five"), CONTRACT)

    assert not report.is_valid
    assert report.errors[0].check == "field_type"


def test_bool_is_rejected_for_int_field():
    # bool is a subclass of int in Python -- must not silently pass an int check.
    report = validate_record(valid_record(count=True), CONTRACT)

    assert not report.is_valid
    assert report.errors[0].check == "field_type"


def test_enum_violation_is_flagged():
    report = validate_record(valid_record(status="MAYBE"), CONTRACT)

    assert not report.is_valid
    assert report.errors[0].check == "field_enum"


def test_range_violation_is_flagged():
    report = validate_record(valid_record(count=1000), CONTRACT)

    assert not report.is_valid
    assert report.errors[0].check == "field_range"


def test_pattern_violation_is_flagged():
    report = validate_record(valid_record(id="not-the-right-shape"), CONTRACT)

    assert not report.is_valid
    assert report.errors[0].check == "field_pattern"


def test_unexpected_field_is_a_warning_not_an_error():
    record = valid_record()
    record["extra_field"] = "surprise"

    report = validate_record(record, CONTRACT)

    assert report.is_valid  # warning only
    assert len(report.warnings) == 1
    assert report.warnings[0].check == "unexpected_fields"


def test_validate_records_merges_every_record():
    records = [valid_record(id="w-1"), valid_record(id="w-2", count=-5)]

    report = validate_records(records, CONTRACT)

    assert not report.is_valid
    assert len(report.errors) == 1
