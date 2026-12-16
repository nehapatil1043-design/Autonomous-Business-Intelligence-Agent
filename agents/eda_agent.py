"""Agent 3 – EDA. Descriptive statistics, distributions, correlations, trend tests, outliers and visualisation recommendations."""
from __future__ import annotations
import numpy as np, pandas as pd
from scipy import stats

def describe_numeric(s: pd.Series) -> dict:
    s = s.dropna()
    if s.empty: return {}
    mode = s.mode(); q = s.quantile([.05, .25, .5, .75, .95])
    return dict(count=int(len(s)), mean=float(s.mean()), median=float(s.median()), mode=float(mode.iloc[0]) if len(mode) else None, std=float(s.std()), min=float(s.min()), max=float(s.max()),
                p05=float(q[.05]), p25=float(q[.25]), p75=float(q[.75]), p95=float(q[.95]), skew=float(stats.skew(s)), kurtosis=float(stats.kurtosis(s)),
                outliers_iqr=int(((s < q[.25] - 1.5 * (q[.75] - q[.25])) | (s > q[.75] + 1.5 * (q[.75] - q[.25]))).sum()))

def eda(tables: dict[str, pd.DataFrame], sales: pd.DataFrame) -> dict:
    out: dict = dict(tables={}, recommendations=[])
    for t, df in tables.items():
        out["tables"][t] = dict(rows=len(df), columns=len(df.columns), missing_cells=int(df.isna().sum().sum()), numeric=list(df.select_dtypes("number").columns)[:12])
    num = {c: describe_numeric(sales[c]) for c in ["net_revenue", "profit", "quantity", "discount_amount"] if c in sales}
    out["sales_stats"] = num
    nr = sales.net_revenue.sample(min(len(sales), 5000), random_state=1)
    out["normality"] = dict(net_revenue_dagostino_p=float(stats.normaltest(nr).pvalue), interpretation="Revenue per line is strongly non-normal (right-skewed); use medians / robust methods." if stats.normaltest(nr).pvalue < 0.05 else "Approximately normal.")
    corr = sales[["quantity", "gross_revenue", "discount_amount", "net_revenue", "cost", "profit"]].corr()
    pairs = corr.where(np.triu(np.ones(corr.shape), 1).astype(bool)).stack().sort_values(key=abs, ascending=False)
    out["correlation_matrix"] = corr; out["top_correlations"] = [(a, b, float(v)) for (a, b), v in pairs.head(5).items()]
    m = sales.groupby("order_month").net_revenue.sum()
    if len(m) >= 6:
        lr = stats.linregress(np.arange(len(m)), m.values)
        out["trend"] = dict(slope_per_month=float(lr.slope), r2=float(lr.rvalue ** 2), p_value=float(lr.pvalue), direction="upward" if lr.slope > 0 else "downward", significant=bool(lr.pvalue < 0.05))
    cv = m.std() / m.mean(); out["monthly_volatility_cv"] = float(cv)
    out["summary"] = [f"{len(sales):,} sales lines; median line revenue ${num['net_revenue']['median']:,.0f} vs mean ${num['net_revenue']['mean']:,.0f} (skew {num['net_revenue']['skew']:.1f})."]
    if "trend" in out: out["summary"].append(f"Monthly revenue shows a {'statistically significant ' if out['trend']['significant'] else 'non-significant '}{out['trend']['direction']} trend of ${out['trend']['slope_per_month']:,.0f}/month (R²={out['trend']['r2']:.2f}).")
    out["recommendations"] = ["Line chart of monthly revenue and profit with trend", "Heat-map of revenue by month × region to expose seasonality and gaps", "Histogram / box-plot of order values (log-scale) to show skew and outliers",
                              "Bar charts for category, channel and region comparisons", "Scatter of discount rate vs margin per product"]
    return out

def eda_agent(state: dict) -> dict:
    from analytics.bundle import init_bundle
    b = init_bundle(state["tables"], **state.get("filters", {}))
    return {"bundle": b, "eda": eda(state["tables"], b["sales"])}
