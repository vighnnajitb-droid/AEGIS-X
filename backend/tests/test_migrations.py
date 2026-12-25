"""Regression tests ensuring Alembic migrations work from a completely empty database."""

from pathlib import Path
import tempfile

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, inspect

from app.core.config import get_settings
from app.database.base import Base
import app.models  # noqa: F401 - register all ORM models

BACKEND_ROOT = Path(__file__).resolve().parent.parent


def _make_alembic_config(db_path: Path) -> Config:
    cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_path.as_posix()}")
    return cfg


def test_alembic_upgrade_head_from_empty_database(monkeypatch) -> None:
    """Verify 0001 -> 0002 -> 0003 -> 0004 succeeds with ZERO create_all() calls."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_file = Path(tmpdir) / "fresh_alembic.db"
        sync_url = f"sqlite:///{db_file.as_posix()}"
        monkeypatch.setenv("DATABASE_SYNC_URL", sync_url)
        monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db_file.as_posix()}")
        get_settings.cache_clear()

        try:
            cfg = _make_alembic_config(db_file)
            command.upgrade(cfg, "head")

            engine = create_engine(sync_url)
            try:
                with engine.connect() as conn:
                    ctx = MigrationContext.configure(conn)
                    assert ctx.get_current_revision() == "0004_phases3_8_full_platform"

                    inspector = inspect(conn)
                    migrated_tables = set(inspector.get_table_names())
                    expected_tables = set(Base.metadata.tables.keys())
                    missing = expected_tables - migrated_tables
                    assert not missing, f"Missing tables after upgrade head: {missing}"

                    complaint_cols = {
                        c["name"] for c in inspector.get_columns("complaints")
                    }
                    assert "contact_phone" in complaint_cols
                    assert "raw_record_json" in complaint_cols
                    assert "import_id" in complaint_cols
            finally:
                engine.dispose()

            # Re-running upgrade head must be a safe no-op
            command.upgrade(cfg, "head")

            # Full downgrade and re-upgrade round-trip must succeed cleanly
            command.downgrade(cfg, "base")
            command.upgrade(cfg, "head")
        finally:
            get_settings.cache_clear()
