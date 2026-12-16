from __future__ import annotations
import numpy as np, pandas as pd

def latest_inventory(inv: pd.DataFrame, products: pd.DataFrame) -> pd.DataFrame:
    last = inv.snapshot_date.max()
    t = inv[inv.snapshot_date == last].merge(products[["product_id", "product_name", "category", "unit_cost", "supplier_id"]], on="product_id")
    t["inventory_value"] = t.stock_on_hand * t.unit_cost
    t["low_stock"] = t.stock_on_hand <= t.reorder_level
    return t

def demand_forecast(inv: pd.DataFrame, horizon_months: int = 1) -> pd.DataFrame:
    """Next-month unit demand = mean of last 3 months × seasonal factor (same-month-last-year ÷ trailing-3-month avg a year ago), clipped 0.7–1.6.
    Deliberately simple & explainable; see docs for limitations."""
    inv = inv.copy(); inv["m"] = inv.snapshot_date.dt.to_period("M")
    piv = inv.pivot_table(index="product_id", columns="m", values="units_sold", aggfunc="sum").sort_index(axis=1)
    cols = list(piv.columns); nxt = cols[-1] + horizon_months
    base = piv[cols[-3:]].mean(axis=1)
    factor = pd.Series(1.0, index=piv.index)
    ly = nxt - 12
    if ly in piv.columns and (ly - 3) in piv.columns:
        prev3 = piv[[ly - 3, ly - 2, ly - 1]].mean(axis=1).replace(0, np.nan)
        factor = (piv[ly] / prev3).clip(0.7, 1.6).fillna(1.0)
    return pd.DataFrame({"product_id": piv.index, "forecast_units": (base * factor).round(0).values, "avg_last_3m": base.values, "seasonal_factor": factor.values})

def shortage_risk(inv: pd.DataFrame, products: pd.DataFrame, suppliers: pd.DataFrame | None = None) -> pd.DataFrame:
    cur = latest_inventory(inv, products)
    f = demand_forecast(inv)
    t = cur.merge(f, on="product_id")
    t["months_of_cover"] = t.stock_on_hand / t.forecast_units.replace(0, np.nan)
    if suppliers is not None:
        t = t.merge(suppliers[["supplier_id", "lead_time_days"]], on="supplier_id", how="left")
    else: t["lead_time_days"] = 21
    t["lead_time_months"] = t.lead_time_days.fillna(21) / 30
    t["risk"] = np.select([t.stock_on_hand == 0, t.months_of_cover < t.lead_time_months, t.low_stock], ["Stocked out", "High", "Medium"], "Low")
    t["recent_stockouts"] = t.product_id.map(inv[inv.snapshot_date >= inv.snapshot_date.max() - pd.DateOffset(months=3)].groupby("product_id").stockout_flag.sum())
    return t.sort_values("months_of_cover")

def turnover(inv: pd.DataFrame, products: pd.DataFrame, months: int = 6) -> pd.DataFrame:
    r = inv[inv.snapshot_date >= inv.snapshot_date.max() - pd.DateOffset(months=months - 1)]
    g = r.groupby("product_id").agg(sold=("units_sold", "sum"), avg_stock=("stock_on_hand", "mean")).reset_index()
    g["turnover_annualised"] = (g.sold * 12 / months) / g.avg_stock.replace(0, np.nan)
    return g.merge(products[["product_id", "product_name", "category"]], on="product_id").sort_values("turnover_annualised")
