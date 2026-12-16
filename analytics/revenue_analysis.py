from __future__ import annotations
import numpy as np, pandas as pd

def kpis(s: pd.DataFrame) -> dict:
    rev, prof = float(s.net_revenue.sum()), float(s.profit.sum())
    orders = int(s.order_id.nunique())
    return dict(total_revenue=rev, total_profit=prof, profit_margin=prof / rev if rev else 0.0, total_orders=orders,
                total_customers=int(s.customer_id.nunique()), avg_order_value=rev / orders if orders else 0.0, units_sold=int(s.quantity.sum()),
                discount_rate=float(s.discount_amount.sum() / s.gross_revenue.sum()) if s.gross_revenue.sum() else 0.0)

def monthly(s: pd.DataFrame) -> pd.DataFrame:
    m = s.groupby("order_month").agg(revenue=("net_revenue", "sum"), profit=("profit", "sum"), cogs=("cost", "sum"),
                                     orders=("order_id", "nunique"), customers=("customer_id", "nunique"), units=("quantity", "sum")).reset_index()
    m["margin"] = m.profit / m.revenue
    m["mom_growth"] = m.revenue.pct_change()
    m["yoy_growth"] = m.revenue.pct_change(12)
    m["date"] = pd.to_datetime(m.order_month + "-01")
    return m

def sales_growth(s: pd.DataFrame) -> dict:
    m = monthly(s)
    if len(m) < 2: return dict(mom=np.nan, yoy=np.nan, latest_month=None)
    last = m.iloc[-1]
    return dict(mom=float(last.mom_growth), yoy=float(last.yoy_growth) if len(m) > 12 else np.nan, latest_month=last.order_month)

def compare_periods(s: pd.DataFrame, a: tuple[str, str], b: tuple[str, str]) -> dict:
    """a, b = (start, end) date strings. Returns KPI deltas of b vs a."""
    ka = kpis(s[(s.order_date >= a[0]) & (s.order_date <= a[1])]); kb = kpis(s[(s.order_date >= b[0]) & (s.order_date <= b[1])])
    return {k: dict(a=ka[k], b=kb[k], change=(kb[k] - ka[k]) / ka[k] if ka[k] else np.nan) for k in ka}

def explain_change(s: pd.DataFrame, month_a: str, month_b: str, dims=("region_name", "category", "channel")) -> dict:
    """Root-cause decomposition of revenue change month_a → month_b."""
    A, B = s[s.order_month == month_a], s[s.order_month == month_b]
    ra, rb = A.net_revenue.sum(), B.net_revenue.sum()
    na, nb = A.order_id.nunique(), B.order_id.nunique()
    aova, aovb = ra / max(na, 1), rb / max(nb, 1)
    out = dict(month_a=month_a, month_b=month_b, revenue_a=float(ra), revenue_b=float(rb), delta=float(rb - ra), pct=float((rb - ra) / ra) if ra else np.nan,
               volume_effect=float((nb - na) * aova), aov_effect=float(nb * (aovb - aova)), orders_a=int(na), orders_b=int(nb), aov_a=float(aova), aov_b=float(aovb), drivers={})
    for d in dims:
        t = pd.concat([A.groupby(d).net_revenue.sum().rename("a"), B.groupby(d).net_revenue.sum().rename("b")], axis=1).fillna(0)
        t["delta"] = t.b - t.a
        t["share_of_change"] = t.delta / (rb - ra) if rb != ra else np.nan
        out["drivers"][d] = t.sort_values("delta").reset_index()
    return out

def revenue_vs_target(s: pd.DataFrame, targets: pd.DataFrame) -> pd.DataFrame:
    a = s.groupby(["region_id", "order_month"]).net_revenue.sum().reset_index()
    t = targets.rename(columns={"target_month": "order_month"}).merge(a, on=["region_id", "order_month"], how="left").fillna({"net_revenue": 0})
    t["attainment"] = t.net_revenue / t.revenue_target
    return t
