"""Real, unmocked tests for statistical outlier detection."""

from __future__ import annotations

from game_data_qa.anomaly import find_outliers_by_group, validate_no_statistical_outliers


def make_records(group: str, values: list[float]) -> list[dict]:
    return [
        {"key": f"{group}-{i}", "group": group, "value": v}
        for i, v in enumerate(values)
    ]


def test_no_outliers_in_a_tight_cluster():
    records = make_records("A", [10, 11, 9, 10, 12, 9, 10])

    outliers = find_outliers_by_group(records, "group", "value", "key", z_threshold=3.0)

    assert outliers == []


def test_flags_a_clear_outlier():
    # A single extreme value in a *small* group drags the mean/stdev up
    # with it (the well-known "masking" effect of naive z-scores), so this
    # uses a wider base of normal points to keep the outlier's own value
    # from dominating the stdev it's being measured against.
    normal = [10, 11, 9, 10, 12, 9, 10, 11, 9, 10, 12, 9, 10, 11, 9]
    records = make_records("A", normal + [100])

    outliers = find_outliers_by_group(records, "group", "value", "key", z_threshold=3.0)

    assert len(outliers) == 1
    assert outliers[0].value == 100


def test_skips_groups_smaller_than_min_group_size():
    records = make_records("A", [10, 1000])  # only 2 records

    outliers = find_outliers_by_group(
        records, "group", "value", "key", z_threshold=3.0, min_group_size=5
    )

    assert outliers == []


def test_skips_groups_with_zero_variance():
    records = make_records("A", [10, 10, 10, 10, 10])

    outliers = find_outliers_by_group(records, "group", "value", "key", z_threshold=3.0)

    assert outliers == []


def test_groups_are_evaluated_independently():
    # Group B's values would look extreme by Group A's stats, but not by
    # its own -- each group must use its own mean/stdev.
    records = make_records("A", [10, 11, 9, 10, 12, 9]) + make_records(
        "B", [1000, 1010, 990, 1000, 1020, 990]
    )

    outliers = find_outliers_by_group(records, "group", "value", "key", z_threshold=3.0)

    assert outliers == []


def test_validate_no_statistical_outliers_reports_as_warning():
    normal = [10, 11, 9, 10, 12, 9, 10, 11, 9, 10, 12, 9, 10, 11, 9]
    records = make_records("A", normal + [100])

    report = validate_no_statistical_outliers(records, "group", "value", "key")

    assert report.is_valid  # warnings don't fail validity
    assert len(report.warnings) == 1
    assert report.warnings[0].check == "statistical_outlier"
