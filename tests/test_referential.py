"""Real, unmocked tests for referential integrity checks."""

from __future__ import annotations

from game_data_qa.referential import check_foreign_key, check_orphaned_parents


def test_check_foreign_key_passes_when_all_resolve():
    parents = [{"id": "a"}, {"id": "b"}]
    children = [{"cid": "1", "parent_id": "a"}, {"cid": "2", "parent_id": "b"}]

    report = check_foreign_key(children, "cid", "parent_id", parents, "id", "Child->Parent")

    assert report.is_valid


def test_check_foreign_key_flags_unresolved_fk():
    parents = [{"id": "a"}]
    children = [{"cid": "1", "parent_id": "a"}, {"cid": "2", "parent_id": "missing"}]

    report = check_foreign_key(children, "cid", "parent_id", parents, "id", "Child->Parent")

    assert not report.is_valid
    assert "missing" in report.errors[0].message


def test_check_orphaned_parents_flags_parent_with_no_children():
    parents = [{"id": "a"}, {"id": "b"}]
    children = [{"parent_id": "a"}]

    report = check_orphaned_parents(parents, "id", children, "parent_id", "Parent<-Child")

    assert len(report.warnings) == 1
    assert "'b'" in report.warnings[0].message
    assert report.is_valid  # warning severity, doesn't fail validity
