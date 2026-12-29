from logging.config import fileConfig

from alembic import context

from app.db.database import Base, DATABASE_URL, engine

# Import all models so SQLAlchemy registers their tables.
import app.models.monitoring_area
import app.models.satellite_image
import app.models.detection
import app.models.infrastructure_asset
import app.models.case
import app.models.user
import app.models.area_access
import app.models.permit
from app.models.asset_source import Registry
import app.models.password_reset
import app.models.password_reset_rate_limit


config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


# Enable Alembic automatic model detection.
target_metadata = [Base.metadata, Registry.metadata]

# PostGIS-managed objects must not be treated as application objects.
POSTGIS_SYSTEM_TABLES = {
    "spatial_ref_sys",
    "topology",
    "layer",
}

# These indexes are intentionally created and managed by our
# PostGIS migration rather than SQLAlchemy model metadata.
POSTGIS_MANAGED_INDEXES = {
    "idx_monitoring_areas_geometry_gist",
    "idx_infrastructure_assets_location_gist",
    "idx_detections_geometry_gist",
}


def include_object(object, name, type_, reflected, compare_to):
    """Exclude extension objects and preserve manually managed indexes."""

    if type_ == "table" and reflected:
        if name in POSTGIS_SYSTEM_TABLES:
            return False

    if type_ == "index" and reflected:
        if name in POSTGIS_MANAGED_INDEXES:
            return False

    return True


def run_migrations_offline() -> None:
    context.configure(
        url=DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        render_as_batch=str(DATABASE_URL).startswith("sqlite:"),
        include_object=include_object,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    with engine.connect() as connection:

        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            render_as_batch=(
                connection.dialect.name == "sqlite"
            ),
            include_object=include_object,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
