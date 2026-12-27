"""Exercise real Alembic revision discovery without opening a database."""
from pathlib import Path

import pytest
from alembic.config import Config

from scripts.verify_permit_postgis import CHAIN, validate_chain


@pytest.fixture
def history(tmp_path):
    base = Path(__file__).resolve().parents[1] / "migrations" / "versions"
    versions = tmp_path / "versions"
    versions.mkdir()
    for path in base.glob("*.py"):
        if path.name.startswith(CHAIN):
            (versions / path.name).write_bytes(path.read_bytes())
    cfg = Config()
    cfg.set_main_option("script_location", str(tmp_path))
    return cfg, versions


def add(versions, name, parent):
    (versions / f"{name}.py").write_text(
        f"revision = {name!r}\ndown_revision = {parent!r}\n", encoding="utf-8"
    )


def test_permit_head_and_linear_descendants(history):
    cfg, versions = history
    assert validate_chain(cfg) == CHAIN[-1]
    add(versions, "next_auth", CHAIN[-1])
    assert validate_chain(cfg) == "next_auth"
    add(versions, "next_audit", "next_auth")
    assert validate_chain(cfg) == "next_audit"


def test_parallel_and_merged_histories_are_rejected(history):
    cfg, versions = history
    for rev in ("left", "right"):
        add(versions, rev, CHAIN[-1])
    with pytest.raises(RuntimeError, match="one migration head"):
        validate_chain(cfg)
    add(versions, "merge", ("left", "right"))
    with pytest.raises(RuntimeError, match="Nonlinear"):
        validate_chain(cfg)


def test_missing_permit_migration_is_rejected(history):
    cfg, versions = history
    next(versions.glob(f"{CHAIN[-1]}*.py")).unlink()
    with pytest.raises(RuntimeError, match="History through"):
        validate_chain(cfg)
