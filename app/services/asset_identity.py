"""Identify repeated registrations without conflating campuses and facilities."""
import unicodedata

from shapely.geometry import shape
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.spatial import from_storage
from app.models.infrastructure_asset import InfrastructureAssetDB as Asset
from app.schemas.infrastructure_asset import InfrastructureAssetCreate


def _key(value: str) -> str:
    return " ".join(unicodedata.normalize("NFC", value).casefold().split())


def duplicate_exists(db: Session, asset: InfrastructureAssetCreate, location) -> bool:
    """Call after locking the area. Compare only geometries in the storage CRS."""
    stmt = select(Asset).where(Asset.monitoring_area_id == asset.monitoring_area_id)
    if db.get_bind().dialect.name == "postgresql":
        # PostGIS can use the GiST bounding-box filter before comparing shapes.
        stmt = stmt.where(func.ST_Equals(Asset.location, location))
    label = (_key(asset.asset_name), _key(asset.asset_type))
    geom = shape(from_storage(location))
    return any(
        (_key(row.asset_name), _key(row.asset_type)) == label
        and geom.equals(shape(from_storage(row.location)))
        for row in db.scalars(stmt)
    )
