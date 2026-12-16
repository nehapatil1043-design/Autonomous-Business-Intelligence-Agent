"""SQLAlchemy engine management. Works with PostgreSQL (production) and SQLite (demo)."""
from __future__ import annotations
from functools import lru_cache
from sqlalchemy import create_engine, inspect
from sqlalchemy.engine import Engine
from utils.config import DATABASE_URL

@lru_cache(maxsize=4)
def get_engine(url: str | None = None) -> Engine:
    url = url or DATABASE_URL
    kw = {"pool_pre_ping": True} if not url.startswith("sqlite") else {}
    return create_engine(url, future=True, **kw)

def is_postgres(engine: Engine) -> bool:
    return engine.dialect.name == "postgresql"

def db_has_data(engine: Engine | None = None) -> bool:
    try:
        eng = engine or get_engine()
        return "sales" in inspect(eng).get_table_names()
    except Exception:
        return False

def schema_description(engine: Engine | None = None, tables: list[str] | None = None) -> str:
    """Compact schema text given to the SQL agent / LLM."""
    eng = engine or get_engine(); insp = inspect(eng); out = []
    for t in sorted(insp.get_table_names() + insp.get_view_names()):
        if tables and t not in tables: continue
        out.append(f"{t}({', '.join(c['name'] for c in insp.get_columns(t))})")
    return "\n".join(out)
