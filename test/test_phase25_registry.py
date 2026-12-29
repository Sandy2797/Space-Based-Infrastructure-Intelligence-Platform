"""Check the pilot revision remains on the single shared chain as it grows."""
from pathlib import Path

from alembic.script import ScriptDirectory

from app.models.asset_source import Registry


def test_registry_chain():
    scripts = ScriptDirectory(str(Path(__file__).resolve().parents[1] / "migrations"))
    head, = scripts.get_heads()
    chain = list(scripts.iterate_revisions(head, "base"))
    assert all(not entry.is_merge_point for entry in chain)
    by_id = {entry.revision: entry.down_revision for entry in chain}
    assert by_id["f031be97a2c4"] == "e7c4a9b21d63"
    assert by_id["e7c4a9b21d63"] == "de91b603ad72"


def test_registry_foreign_keys_resolve():
    tables = Registry.metadata.tables
    assert {"asset_source_versions", "asset_source_decisions", "asset_source_links"} <= set(tables)
    targets = {key.column.table.name for table in tables.values() for key in table.foreign_keys}
    assert {"users", "monitoring_areas", "infrastructure_assets",
            "asset_source_versions", "asset_source_decisions"} <= targets
