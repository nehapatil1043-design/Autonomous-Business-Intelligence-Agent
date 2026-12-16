"""Single place where DataFrames are loaded: database first, CSV fallback. Also builds the enriched sales fact table."""
from __future__ import annotations
import pandas as pd
from sqlalchemy import text
from database.connection import get_engine, db_has_data
from utils.config import DATA_DIR
from utils.schema import TABLE_SPECS, LOAD_ORDER

_CACHE: dict[str, dict] = {}

def parse_dates(tables: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    for name, df in tables.items():
        for c in TABLE_SPECS.get(name, {}).get("date_cols", []):
            if c in df: df[c] = pd.to_datetime(df[c], errors="coerce")
    return tables

def load_tables(source: str = "auto", url: str | None = None, use_cache: bool = True) -> dict[str, pd.DataFrame]:
    """source: 'auto' | 'database' | 'csv'."""
    key = f"{source}:{url}"
    if use_cache and key in _CACHE: return _CACHE[key]
    tables = {}
    if source in ("auto", "database"):
        eng = get_engine(url)
        if db_has_data(eng):
            with eng.connect() as c:
                tables = {t: pd.read_sql(text(f"SELECT * FROM {t}"), c) for t in LOAD_ORDER}
        elif source == "database":
            raise RuntimeError("Database has no data. Run: python -m database.load_data")
    if not tables:
        tables = {t: pd.read_csv(DATA_DIR / f"{t}.csv") for t in LOAD_ORDER}
    tables = parse_dates(tables)
    _CACHE[key] = tables
    return tables

def clear_cache(): _CACHE.clear()

def build_sales(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Enriched sales fact table. Uses `sales` if present, else derives it from orders + order_items + products."""
    if "sales" in tables and len(tables["sales"]):
        s = tables["sales"].copy()
    else:
        o, i, p = tables["orders"], tables["order_items"], tables["products"]
        s = i.merge(o, on="order_id").merge(p[["product_id", "category"]], on="product_id")
        s = s[s.status == "Completed"]
        s = s.assign(net_revenue=s.line_revenue, cost=s.line_cost, profit=s.line_profit, gross_revenue=s.quantity * s.unit_price)
        s["discount_amount"] = s.gross_revenue - s.net_revenue
    s["order_date"] = pd.to_datetime(s["order_date"])
    s["order_month"] = s.order_date.dt.strftime("%Y-%m")
    s["year"], s["quarter"], s["month_num"] = s.order_date.dt.year, s.order_date.dt.quarter, s.order_date.dt.month
    if "products" in tables:
        s = s.merge(tables["products"][["product_id", "product_name", "subcategory"]], on="product_id", how="left")
    if "regions" in tables:
        s = s.merge(tables["regions"][["region_id", "region_name"]], on="region_id", how="left")
    if "customers" in tables:
        s = s.merge(tables["customers"][["customer_id", "segment"]], on="customer_id", how="left")
    return s.reset_index(drop=True)

def filter_sales(s: pd.DataFrame, start=None, end=None, regions=None, categories=None, channels=None) -> pd.DataFrame:
    if start is not None: s = s[s.order_date >= pd.Timestamp(start)]
    if end is not None: s = s[s.order_date <= pd.Timestamp(end)]
    if regions: s = s[s.region_name.isin(regions)]
    if categories: s = s[s.category.isin(categories)]
    if channels: s = s[s.channel.isin(channels)]
    return s
