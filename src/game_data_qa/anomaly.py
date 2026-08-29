"""Statistical outlier detection over numeric fields, grouped by category
(e.g. transaction amount grouped by transaction type).

This is a data-integrity signal, not a cheat/fraud-detection system: a
flagged record means "this value is statistically unusual for its group
and worth a human looking at it" -- it might be a data pipeline bug (unit
conversion error, duplicate-counted event), a legitimate rare event (a
big one-off IAP purchase), or, yes, sometimes evidence of an exploit. This
module only computes the statistics and flags outliers; it draws no
conclusion about *why* a value is unusual.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from typing import Sequence

from game_data_qa.contracts import ValidationReport


@dataclass(frozen=True)
class OutlierResult:
    group: str
    record_key: str
    value: float
    group_mean: float
    group_stdev: float
    z_score: float


def find_outliers_by_group(
    records: Sequence[dict],
    group_field: str,
    value_field: str,
    key_field: str,
    z_threshold: float = 3.0,
    min_group_size: int = 5,
) -> list[OutlierResult]:
    """Flag records whose value is more than `z_threshold` standard
    deviations from its group's mean. Groups smaller than `min_group_size`
    are skipped -- a stdev computed from a handful of points is too noisy
    to threshold sensibly.

    Note the well-known limitation of naive z-scores: in a small group, a
    single extreme value inflates the mean/stdev it's then measured
    against ("masking"), which can let it slide under the threshold. This
    is fine for the group sizes real transaction data tends to produce
    (dozens to thousands of rows per type), but don't rely on this to
    reliably catch a single wild value in a tiny group.
    """
    by_group: dict[str, list[dict]] = {}
    for r in records:
        by_group.setdefault(r[group_field], []).append(r)

    outliers = []
    for group, group_records in by_group.items():
        if len(group_records) < min_group_size:
            continue

        values = [r[value_field] for r in group_records]
        mean = statistics.mean(values)
        stdev = statistics.pstdev(values)
        if stdev == 0:
            continue  # every value identical -- nothing can be an outlier

        for r in group_records:
            value = r[value_field]
            z = (value - mean) / stdev
            if abs(z) > z_threshold:
                outliers.append(
                    OutlierResult(
                        group=group,
                        record_key=r[key_field],
                        value=value,
                        group_mean=mean,
                        group_stdev=stdev,
                        z_score=z,
                    )
                )
    return outliers


def validate_no_statistical_outliers(
    records: Sequence[dict],
    group_field: str,
    value_field: str,
    key_field: str,
    z_threshold: float = 3.0,
    min_group_size: int = 5,
) -> ValidationReport:
    report = ValidationReport()
    for o in find_outliers_by_group(
        records, group_field, value_field, key_field, z_threshold, min_group_size
    ):
        report.add(
            "statistical_outlier",
            f"'{o.record_key}' in group '{o.group}' has {value_field}="
            f"{o.value}, {o.z_score:+.2f} std devs from the group mean "
            f"{o.group_mean:.2f} (stdev {o.group_stdev:.2f}) -- worth a look.",
            severity="warning",
        )
    return report
