from __future__ import annotations
import numpy as np, pandas as pd

def rfm(s: pd.DataFrame, asof: pd.Timestamp | None = None) -> pd.DataFrame:
    asof = asof or s.order_date.max()
    g = s.groupby("customer_id").agg(last=("order_date", "max"), frequency=("order_id", "nunique"), monetary=("net_revenue", "sum"), profit=("profit", "sum")).reset_index()
    g["recency"] = (asof - g["last"]).dt.days
    sc = lambda x, asc: pd.qcut(x.rank(method="first", ascending=asc), 5, labels=[1, 2, 3, 4, 5]).astype(int)
    g["R"], g["F"], g["M"] = sc(g.recency, False), sc(g.frequency, True), sc(g.monetary, True)
    def seg(r):
        if r.R >= 4 and r.F >= 4: return "Champions"
        if r.R <= 2 and r.F >= 4: return "Can't Lose Them"
        if r.R <= 2 and r.F >= 3: return "At Risk"
        if r.F >= 4: return "Loyal"
        if r.R >= 4 and r.F <= 2: return "New / Promising"
        if r.R >= 3 and r.F >= 2: return "Potential Loyalists"
        if r.R <= 2: return "Hibernating"
        return "Needs Attention"
    g["segment_rfm"] = g.apply(seg, axis=1)
    return g.drop(columns="last")

def rfm_summary(r: pd.DataFrame) -> pd.DataFrame:
    return r.groupby("segment_rfm").agg(customers=("customer_id", "count"), avg_recency=("recency", "mean"), avg_frequency=("frequency", "mean"),
                                         avg_monetary=("monetary", "mean"), total_revenue=("monetary", "sum")).reset_index().sort_values("total_revenue", ascending=False)

def annual_churn_rate(s: pd.DataFrame) -> float:
    end = s.order_date.max(); mid, start = end - pd.Timedelta(days=365), end - pd.Timedelta(days=730)
    base = set(s[(s.order_date > start) & (s.order_date <= mid)].customer_id)
    if len(base) < 30: return 0.4
    return 1 - len(base & set(s[s.order_date > mid].customer_id)) / len(base)

def clv(s: pd.DataFrame) -> pd.DataFrame:
    """Simple, transparent CLV: AOV × orders/yr × gross margin × expected lifetime (1/annual churn, capped 1-5 yrs)."""
    churn = annual_churn_rate(s); life = float(np.clip(1 / max(churn, 0.05), 1, 5))
    g = s.groupby("customer_id").agg(first=("order_date", "min"), last=("order_date", "max"), orders=("order_id", "nunique"), revenue=("net_revenue", "sum"), profit=("profit", "sum")).reset_index()
    g["tenure_yrs"] = ((g["last"] - g["first"]).dt.days / 365).clip(lower=0.25)
    g["aov"] = g.revenue / g.orders; g["orders_per_year"] = g.orders / g.tenure_yrs; g["margin"] = g.profit / g.revenue
    g["predicted_clv"] = (g.aov * g.orders_per_year * g.margin * life).clip(lower=0)
    g.attrs.update(annual_churn=churn, lifetime_years=life)
    return g

def new_vs_returning(s: pd.DataFrame) -> pd.DataFrame:
    first = s.groupby("customer_id").order_month.min().rename("cohort")
    t = s.drop_duplicates(["order_id"]).merge(first, on="customer_id")
    t["type"] = np.where(t.order_month == t.cohort, "New", "Returning")
    return t.groupby(["order_month", "type"]).agg(customers=("customer_id", "nunique"), revenue=("net_revenue", "sum")).reset_index()

def monthly_retention(s: pd.DataFrame) -> pd.DataFrame:
    act = s.groupby("order_month").customer_id.apply(set).sort_index(); rows, prev = [], None
    for m, cur in act.items():
        if prev is not None and len(prev): rows.append((m, len(prev & cur) / len(prev)))
        prev = cur
    return pd.DataFrame(rows, columns=["order_month", "retention_rate"])

def segment_summary(s: pd.DataFrame) -> pd.DataFrame:
    t = s.groupby("segment").agg(customers=("customer_id", "nunique"), orders=("order_id", "nunique"), revenue=("net_revenue", "sum"), profit=("profit", "sum")).reset_index()
    t["aov"] = t.revenue / t.orders; t["revenue_per_customer"] = t.revenue / t.customers
    return t

def purchasing_behaviour(s: pd.DataFrame) -> dict:
    o = s.groupby("order_id").agg(c=("customer_id", "first"), rev=("net_revenue", "sum"), items=("quantity", "sum"), d=("order_date", "first"))
    per = o.groupby("c").size()
    return dict(repeat_rate=float((per > 1).mean()), avg_orders_per_customer=float(per.mean()), avg_items_per_order=float(o["items"].mean()),
                weekday_share=o.d.dt.day_name().value_counts(normalize=True).to_dict())
