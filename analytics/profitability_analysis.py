from __future__ import annotations
import numpy as np, pandas as pd

def marketing_spend_by_month(campaigns: pd.DataFrame) -> pd.Series:
    rows = []
    for c in campaigns.itertuples():
        days = pd.date_range(c.start_date, c.end_date)
        rows += [(d.strftime("%Y-%m"), c.spend / len(days)) for d in days]
    return pd.DataFrame(rows, columns=["m", "v"]).groupby("m").v.sum() if rows else pd.Series(dtype=float)

def payroll_by_month(employees: pd.DataFrame, months: list[str]) -> pd.Series:
    out = {}
    for m in months:
        end = pd.Timestamp(m + "-01") + pd.offsets.MonthEnd(0)
        out[m] = employees.loc[employees.hire_date <= end, "annual_salary"].sum() / 12
    return pd.Series(out)

def monthly_pnl(s: pd.DataFrame, campaigns: pd.DataFrame | None = None, employees: pd.DataFrame | None = None) -> pd.DataFrame:
    p = s.groupby("order_month").agg(revenue=("net_revenue", "sum"), cogs=("cost", "sum"), gross_profit=("profit", "sum")).reset_index()
    mk = marketing_spend_by_month(campaigns) if campaigns is not None else pd.Series(dtype=float)
    p["marketing"] = p.order_month.map(mk).fillna(0.0)
    p["payroll"] = p.order_month.map(payroll_by_month(employees, p.order_month.tolist())).fillna(0.0) if employees is not None else 0.0
    p["operating_expenses"] = p.marketing + p.payroll
    p["net_profit"] = p.gross_profit - p.operating_expenses
    p["gross_margin"] = p.gross_profit / p.revenue
    p["net_margin"] = p.net_profit / p.revenue
    return p

def margin_by(s: pd.DataFrame, dim: str) -> pd.DataFrame:
    t = s.groupby(dim).agg(revenue=("net_revenue", "sum"), cogs=("cost", "sum"), profit=("profit", "sum"), discount=("discount_amount", "sum"), gross=("gross_revenue", "sum")).reset_index()
    t["margin"] = t.profit / t.revenue; t["discount_rate"] = t.discount / t.gross
    return t.sort_values("profit", ascending=False)

def discount_impact(s: pd.DataFrame) -> pd.DataFrame:
    rate = (s.discount_amount / s.gross_revenue.replace(0, np.nan)).fillna(0)
    band = pd.cut(rate, [-0.001, 0.0001, 0.10, 0.20, 1.0], labels=["None", "1-10%", "11-20%", ">20%"])
    t = s.assign(band=band).groupby("band", observed=True).agg(lines=("sale_id", "count"), revenue=("net_revenue", "sum"), profit=("profit", "sum")).reset_index()
    t["margin"] = t.profit / t.revenue
    return t
