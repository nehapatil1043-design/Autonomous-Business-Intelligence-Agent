"""Anomaly detection: robust statistics (median/MAD) + Isolation Forest. Every anomaly carries a plain-English explanation."""
from __future__ import annotations
import numpy as np, pandas as pd
from sklearn.ensemble import IsolationForest

COLS = ["type", "entity", "period", "value", "expected", "score", "severity", "direction", "explanation"]

def robust_z(x: pd.Series) -> pd.Series:
    med = x.median(); mad = (x - med).abs().median() * 1.4826
    return (x - med) / (mad if mad > 0 else (x.std() or 1))

def _sev(z): return "High" if abs(z) >= 5 else "Medium" if abs(z) >= 3.5 else "Low"

def daily_revenue_anomalies(s: pd.DataFrame, thr: float = 4.0) -> pd.DataFrame:
    d = s.groupby("order_date").net_revenue.sum().asfreq("D", fill_value=0)
    base = d.rolling(35, min_periods=14, center=True).median()
    resid = np.log1p(d) - np.log1p(base)
    z = robust_z(resid.dropna()); out = []
    for day, zz in z[z.abs() > thr].items():
        out.append(dict(type="Daily revenue", entity="Total", period=day.strftime("%Y-%m-%d"), value=float(d[day]), expected=float(base[day]), score=float(zz), severity=_sev(zz),
                        direction="spike" if zz > 0 else "drop", explanation=f"Revenue ${d[day]:,.0f} vs typical ${base[day]:,.0f} for surrounding weeks ({d[day]/base[day]-1:+.0%})."))
    return pd.DataFrame(out, columns=COLS)

def region_share_anomalies(s: pd.DataFrame, thr: float = 3.5) -> pd.DataFrame:
    rm = s.groupby(["order_month", "region_name"]).net_revenue.sum().unstack(fill_value=0)
    share = rm.div(rm.sum(axis=1), axis=0); out = []
    for r in share.columns:
        z = robust_z(share[r]); med = share[r].median()
        for m, zz in z[z.abs() > thr].items():
            exp_rev = med * rm.loc[m].sum(); act = rm.loc[m, r]
            out.append(dict(type="Regional revenue", entity=r, period=m, value=float(act), expected=float(exp_rev), score=float(zz), severity=_sev(zz), direction="spike" if zz > 0 else "drop",
                            explanation=f"{r} generated ${act:,.0f} in {m}, {act/exp_rev-1:+.0%} vs the ${exp_rev:,.0f} implied by its usual share of company revenue (seasonality-adjusted)."))
    return pd.DataFrame(out, columns=COLS)

def order_anomalies(s: pd.DataFrame, contamination: float = 0.002) -> pd.DataFrame:
    o = s.groupby("order_id").agg(revenue=("net_revenue", "sum"), units=("quantity", "sum"), lines=("sale_id", "count"), disc=("discount_amount", "sum"), gross=("gross_revenue", "sum"), date=("order_date", "first"), cust=("customer_id", "first")).reset_index()
    o["disc_rate"] = o.disc / o.gross.replace(0, np.nan)
    X = np.log1p(o[["revenue", "units", "lines"]]).assign(disc_rate=o.disc_rate.fillna(0))
    iso = IsolationForest(n_estimators=200, contamination=contamination, random_state=42).fit(X)
    o["score"] = -iso.score_samples(X); med = o.revenue.median(); flagged = o[(iso.predict(X) == -1) & (o.revenue > 4 * med)].nlargest(10, "score")   # high-side outliers only
    rows = [dict(type="Unusual order", entity=f"order {r.order_id} (customer {r.cust})", period=r.date.strftime("%Y-%m-%d"), value=float(r.revenue), expected=float(med), score=float(r.score),
                 severity="High" if r.revenue > 10 * med else "Medium", direction="spike", explanation=f"Order of ${r.revenue:,.0f} with {r.units} units ({r.revenue/med:.0f}× the median order of ${med:,.0f}).") for r in flagged.itertuples()]
    return pd.DataFrame(rows, columns=COLS)

def inventory_anomalies(inv: pd.DataFrame, products: pd.DataFrame) -> pd.DataFrame:
    rows = []; names = products.set_index("product_id").product_name
    last = inv.snapshot_date.max(); recent = inv[inv.snapshot_date >= last - pd.DateOffset(months=2)]
    for pid, g in recent.groupby("product_id"):
        if g.stockout_flag.sum() or (g.stock_on_hand == 0).any():
            rows.append(dict(type="Inventory", entity=names.get(pid, pid), period=g.snapshot_date.max().strftime("%Y-%m"), value=float(g.stock_on_hand.iloc[-1]), expected=float(g.reorder_level.iloc[-1]),
                             score=5.0, severity="High", direction="drop", explanation=f"Stock-out in the last 3 months (stock {int(g.stock_on_hand.iloc[-1])} vs reorder level {int(g.reorder_level.iloc[-1])}); sales are being lost."))
    return pd.DataFrame(rows, columns=COLS)

def detect_all(sales: pd.DataFrame, inventory: pd.DataFrame | None = None, products: pd.DataFrame | None = None) -> pd.DataFrame:
    parts = [daily_revenue_anomalies(sales), region_share_anomalies(sales), order_anomalies(sales)]
    if inventory is not None and products is not None: parts.append(inventory_anomalies(inventory, products))
    parts = [p for p in parts if len(p)]
    if not parts: return pd.DataFrame(columns=COLS)
    a = pd.concat(parts, ignore_index=True); a["sev_rank"] = a.severity.map({"High": 0, "Medium": 1, "Low": 2})
    return a.sort_values(["sev_rank", "score"], ascending=[True, False], key=lambda c: c if c.name == "sev_rank" else -c.abs()).drop(columns="sev_rank").reset_index(drop=True)
