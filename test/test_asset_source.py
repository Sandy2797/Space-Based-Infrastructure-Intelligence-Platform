"""Synthetic data in isolated test databases only."""

import pytest
from shapely.geometry import box, mapping
from sqlalchemy import event, select
from sqlalchemy.orm import Session

from app.models.asset_source import Registry, SourceDecision, SourceLink, SourceVersion
from app.models.infrastructure_asset import InfrastructureAssetDB
from app.models.user import UserDB
from app.services.asset_source import register, review, stage
from scripts.asset_source_fixtures import approve, candidate, clearance, count, seed


@pytest.fixture
def registry(isolated_database):
    Registry.metadata.create_all(isolated_database)
    with Session(isolated_database) as db:
        area_id = seed(db)
        db.commit()
        yield db, area_id


@pytest.mark.parametrize("choice", ["Hold", "Keep for verification", "Exclude"])
def test_draft_cannot_import_even_with_clearance(registry, choice):
    db, area = registry
    c = candidate(area)
    v = stage(db, c, actor_id="owner")
    review(db, v, actor_id="owner", decision=choice, evidence="Draft")
    with pytest.raises(PermissionError):
        register(db, v, actor_id="owner", cleared=clearance(c))
    assert count(db, InfrastructureAssetDB) == count(db, SourceLink) == 0


def test_clearance_and_history(registry):
    db, area = registry
    c = candidate(area)
    v = stage(db, c, actor_id="owner")
    with pytest.raises(PermissionError):
        review(db, v, actor_id="owner", decision="Approve", evidence="Uncleared")
    with pytest.raises(ValueError):
        review(db, v, actor_id="owner", decision="Approve", evidence=" ", cleared=clearance(c))
    assert approve(db, c) == v
    with pytest.raises(PermissionError):
        register(db, v, actor_id="owner")
    review(db, v, actor_id="owner", decision="Hold", evidence="Scope changed")
    with pytest.raises(PermissionError):
        register(db, v, actor_id="owner", cleared=clearance(c))
    assert count(db, SourceDecision) == 2


def test_durable_replay(registry):
    db, area = registry
    c = candidate(area)
    v = approve(db, c)
    asset = register(db, v, actor_id="operator", cleared=clearance(c))
    db.commit()
    with Session(db.get_bind()) as other:
        assert stage(other, c, actor_id="owner") == v
        assert register(other, v, actor_id="operator", cleared=clearance(c)) == asset
        assert other.get(InfrastructureAssetDB, asset).criticality is None
        assert other.get(SourceVersion, v).original_name == c.original_name
        assert other.get(SourceVersion, v).geometry == c.model_dump(mode="json")["geometry"]
        link = other.scalars(select(SourceLink)).one()
        assert link.imported_by == "operator"
        assert other.get(SourceDecision, link.decision_id).reviewer_id == "owner"
        assert count(other, InfrastructureAssetDB) == count(other, SourceVersion) == 1


def test_changed_source_and_stale_approval(registry):
    db, area = registry
    c = candidate(area)
    v = approve(db, c)
    register(db, v, actor_id="operator", cleared=clearance(c))
    with pytest.raises(ValueError, match="content changed"):
        stage(db, candidate(area, original_name="Changed"), actor_id="owner")
    newer = candidate(area, snapshot="b"*64, retrieved_at="2026-01-02T00:00:00Z")
    second = stage(db, newer, actor_id="owner")
    with pytest.raises(ValueError, match="Superseded"):
        register(db, v, actor_id="operator", cleared=clearance(c))
    with pytest.raises(PermissionError):
        register(db, second, actor_id="operator", cleared=clearance(newer))
    with pytest.raises(PermissionError):
        review(db, second, actor_id="owner", decision="Approve", evidence="Test",
               cleared=clearance(c))
    with pytest.raises(ValueError, match="Stale"):
        stage(db, c, actor_id="owner")
    approve(db, newer)
    with pytest.raises(ValueError, match="reconciliation"):
        register(db, second, actor_id="operator", cleared=clearance(newer))
    assert count(db, InfrastructureAssetDB) == 1


def test_other_source_cannot_duplicate_existing_asset(registry):
    db, area = registry
    c = candidate(area)
    register(db, approve(db, c), actor_id="operator", cleared=clearance(c))
    other = candidate(area, feature_id="way/2", original_name="SAMPLE CAMPUS")
    with pytest.raises(ValueError, match="duplicate"):
        register(db, approve(db, other), actor_id="operator", cleared=clearance(other))
    assert count(db, SourceLink) == count(db, InfrastructureAssetDB) == 1


def test_reviewer_and_operator(registry):
    db, area = registry
    c = candidate(area)
    with pytest.raises(PermissionError):
        stage(db, c, actor_id="reader")
    v = approve(db, c)
    with pytest.raises(PermissionError):
        register(db, v, actor_id="reader", cleared=clearance(c))
    db.get(UserDB, "owner").status = "suspended"
    db.flush()
    with pytest.raises(PermissionError):
        register(db, v, actor_id="operator", cleared=clearance(c))


def test_rollback_if_receipt_fails(registry):
    db, area = registry
    c = candidate(area)
    v = approve(db, c)
    def fail(*args):
        raise RuntimeError("receipt failed")
    event.listen(SourceLink, "before_insert", fail)
    try:
        with pytest.raises(RuntimeError, match="receipt failed"):
            register(db, v, actor_id="operator", cleared=clearance(c))
    finally:
        event.remove(SourceLink, "before_insert", fail)
    db.commit()
    assert count(db, InfrastructureAssetDB) == count(db, SourceLink) == 0


def test_area_and_input_validation(registry):
    db, area = registry
    with pytest.raises(ValueError, match="Outside"):
        stage(db, candidate(area, geometry=mapping(box(1, 1, 3, 3))), actor_id="owner")
    for fields in ({"snapshot": "bad"}, {"criticality": 5}, {"decision": "Approve"}):
        with pytest.raises(ValueError):
            candidate(area, **fields)
