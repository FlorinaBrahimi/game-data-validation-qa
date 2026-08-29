"""End-to-end tests against the generated clean/dirty fixture datasets
(tests/generate_fixtures.py). The clean fixture is built to be genuinely
self-consistent by construction, not hand-verified by eye; the dirty
fixture plants one instance of each defect this pipeline is meant to
catch.
"""

from __future__ import annotations

from pathlib import Path

from game_data_qa.workflow import run_workflow

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def test_clean_fixture_passes_the_full_pipeline():
    result = run_workflow(str(FIXTURES_DIR / "clean"))

    assert result.ingestion.is_valid
    assert result.succeeded, [i.message for i in result.overall.errors]


def test_dirty_fixture_fails_with_the_expected_finding_categories():
    result = run_workflow(str(FIXTURES_DIR / "dirty"))

    assert result.ingestion.is_valid  # ingestion itself succeeds; content is what's dirty
    assert not result.succeeded

    failing_checks = {i.check for i in result.overall.errors}
    warning_checks = {i.check for i in result.overall.warnings}

    # Planted defects this pipeline should catch:
    assert "field_enum" in failing_checks              # invalid region "MOON"
    assert "referential_integrity" in failing_checks    # orphaned inventory + leaderboard rows
    assert "duplicate_transaction_id" in failing_checks
    assert "amount_sign_matches_type" in failing_checks # SPEND with positive amount
    assert "balance_never_negative" in failing_checks   # oversized SPEND
    assert "balance_reconciliation" in failing_checks   # cascades from the above + a direct bump
    assert "statistical_outlier" in warning_checks       # the planted huge EARN


def test_workflow_aborts_cleanly_on_missing_source_files(tmp_path):
    result = run_workflow(str(tmp_path))  # empty directory, no CSVs at all

    assert not result.ingestion.is_valid
    assert not result.succeeded
    assert result.overall.issues == []  # no content checks ran at all
