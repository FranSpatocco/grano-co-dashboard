from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

ROOT = Path(__file__).resolve().parents[1]


def test_migraciones_llegan_a_head_y_coinciden_con_modelos(tmp_path):
    url = f"sqlite:///{tmp_path / 'm.db'}"
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    cfg.attributes["url"] = url
    command.upgrade(cfg, "head")

    insp = inspect(create_engine(url))
    assert {"categorias", "productos", "ordenes", "orden_items"} <= set(insp.get_table_names())
    assert {"stock", "stock_minimo", "activo"} <= {c["name"] for c in insp.get_columns("productos")}

    # Los modelos no deben tener diferencias pendientes respecto de las migraciones.
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    from app.models import Base

    with create_engine(url).connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diff == []

    command.downgrade(cfg, "base")
