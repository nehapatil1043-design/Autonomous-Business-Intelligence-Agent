"""Create schema + views and load the CSV datasets.   python -m database.load_data [--url URL] [--no-reset]"""
from __future__ import annotations
import argparse, re
import pandas as pd
from sqlalchemy import text
from database.connection import get_engine
from utils.config import DATA_DIR, SQL_DIR
from utils.logger import get_logger
from utils.schema import TABLE_SPECS, LOAD_ORDER

log = get_logger("load_data")

def _statements(path) -> list[str]:
    sql = re.sub(r"--[^\n]*", "", path.read_text())
    return [s.strip() for s in sql.split(";") if s.strip()]

def run_sql_file(engine, path):
    with engine.begin() as conn:
        for st in _statements(path):
            conn.execute(text(st))

def prepare(df: pd.DataFrame, table: str) -> pd.DataFrame:
    df = df.copy()
    for c in TABLE_SPECS[table].get("date_cols", []):
        if c in df: df[c] = pd.to_datetime(df[c]).dt.date
    return df.astype(object).where(df.notna(), None)

def load(url: str | None = None, tables: dict[str, pd.DataFrame] | None = None, reset: bool = True) -> dict[str, int]:
    engine = get_engine(url)
    if reset: run_sql_file(engine, SQL_DIR / "schema.sql")
    counts = {}
    for t in LOAD_ORDER:
        df = tables[t] if tables and t in tables else pd.read_csv(DATA_DIR / f"{t}.csv")
        prepare(df, t).to_sql(t, engine, if_exists="append", index=False, chunksize=500)
        counts[t] = len(df); log.info("loaded %-22s %8d rows", t, len(df))
    run_sql_file(engine, SQL_DIR / "views.sql")
    return counts

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--url"); a = ap.parse_args()
    load(a.url)
