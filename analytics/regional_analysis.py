import numpy as np, pandas as pd

def region_table(s: pd.DataFrame, targets: pd.DataFrame | None = None) -> pd.DataFrame:
    t = s.groupby("region_name").agg(revenue=("net_revenue", "sum"), profit=("profit", "sum"), orders=("order_id", "nunique"), customers=("customer_id", "nunique")).reset_index()
    t["margin"] = t.profit / t.revenue; t["aov"] = t.revenue / t.orders
    months = sorted(s.order_month.unique())
    if len(months) >= 6:
        k = min(6, len(months) // 2); recent, prior = months[-k:], months[-2 * k:-k]
        r = s[s.order_month.isin(recent)].groupby("region_name").net_revenue.sum(); p = s[s.order_month.isin(prior)].groupby("region_name").net_revenue.sum()
        t["growth"] = t.region_name.map((r - p) / p)
    else: t["growth"] = np.nan
    if targets is not None and "region_id" in s:
        ids = s.drop_duplicates("region_name").set_index("region_name").region_id
        tg = targets[targets.target_month.isin(s.order_month.unique())].groupby("region_id").revenue_target.sum()
        t["target"] = t.region_name.map(ids).map(tg); t["attainment"] = t.revenue / t.target
    return t.sort_values("revenue", ascending=False)

def regional_monthly(s): return s.groupby(["order_month", "region_name"]).net_revenue.sum().reset_index()

def underperformers(rt: pd.DataFrame) -> pd.DataFrame:
    flag = pd.Series(False, index=rt.index)
    if "attainment" in rt: flag |= rt.attainment < 0.97
    if rt.growth.notna().any(): flag |= rt.growth < rt.growth.median() - 0.05
    return rt[flag]
