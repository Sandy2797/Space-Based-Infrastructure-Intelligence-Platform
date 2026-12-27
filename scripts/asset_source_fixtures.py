"""Synthetic fixtures for isolated source registry tests only."""
from datetime import datetime, timezone

from shapely.geometry import box, mapping
from sqlalchemy import func, select

from app.db.spatial import to_storage
from app.models.monitoring_area import MonitoringAreaDB
from app.models.user import UserDB
from app.services.asset_source import Candidate, review, stage


def seed(db):
    area = MonitoringAreaDB(name="Fixture", crs="EPSG:4326",
                            geometry=to_storage(mapping(box(0, 0, 2, 2)), db))
    db.add(area)
    for key, role in (("owner", "admin"), ("operator", "admin"), ("reader", "analyst")):
        db.add(UserDB(id=key, role=role, status="active", hashed_password="unused",
                      email=key+"@example.com"))
    db.flush()
    return area.id


def candidate(area_id, **changes):
    return Candidate(**dict(dict(
        area_id=area_id, namespace="fixture", feature_id="way/1", snapshot="a"*64,
        retrieved_at=datetime(2026, 1, 1, tzinfo=timezone.utc), attribution="Test only",
        original_name="  Sample campus  ", asset_type="university",
        original_crs="EPSG:4326", geometry=mapping(box(0.2, 0.2, 0.4, 0.4)),
    ), **changes))


def clearance(item):
    return frozenset({(item.area_id, item.namespace, item.feature_id, item.snapshot)})


def approve(db, item):
    version = stage(db, item, actor_id="owner")
    review(db, version, actor_id="owner", decision="Approve", evidence="Fixture evidence",
           cleared=clearance(item))
    return version


def count(db, model):
    return db.scalar(select(func.count()).select_from(model))
