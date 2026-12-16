"""One call that runs the whole analytics stack and returns a dict of verified results (used by agents, reports, API)."""
from __future__ import annotations
import numpy as np, pandas as pd
from analytics import (revenue_analysis as ra, sales_analysis as sa, profitability_analysis as pa, customer_analysis as ca, product_analysis as pr,
                       regional_analysis as rg, marketing_analysis as ma, inventory_analysis as ia)
from models import forecasting, churn_prediction, anomaly_detection
from utils.data_access import build_sales, filter_sales
from utils.logger import get_logger
log = get_logger("bundle")

def worst_decline(m: pd.DataFrame) -> tuple[str, str] | None:
    d = m.dropna(subset=["mom_growth"])
    if d.empty: return None
    i = d.mom_growth.idxmin(); pos = m.index.get_loc(i)
    return (m.order_month.iloc[pos - 1], m.order_month.iloc[pos]) if d.mom_growth.min() < -0.05 else None

def rca_months(m: pd.DataFrame, anomalies: pd.DataFrame) -> tuple[str, str] | None:
    """Pick the period worth explaining: a flagged regional drop first; otherwise the worst YoY (seasonality-neutral) decline; otherwise the worst MoM drop > 10%."""
    if len(anomalies):
        d = anomalies[(anomalies.type == "Regional revenue") & (anomalies.direction == "drop")]
        if len(d):
            mth = d.iloc[0].period; months = list(m.order_month)
            if mth in months and months.index(mth) > 0: return months[months.index(mth) - 1], mth
    y = m.dropna(subset=["yoy_growth"])
    if len(y) and y.yoy_growth.min() < -0.05:
        mth = y.loc[y.yoy_growth.idxmin(), "order_month"]; i = list(m.order_month).index(mth); return (m.order_month.iloc[i - 12], mth)
    d = m.dropna(subset=["mom_growth"])
    if len(d) and d.mom_growth.min() < -0.10:
        i = m.index.get_loc(d.mom_growth.idxmin()); return m.order_month.iloc[i - 1], m.order_month.iloc[i]
    return None

def init_bundle(tables, start=None, end=None, regions=None, categories=None, channels=None) -> dict:
    full = build_sales(tables); s = filter_sales(full, start, end, regions, categories, channels)
    if s.empty: raise ValueError("No sales rows match the selected filters.")
    return dict(errors=[], period=(s.order_date.min(), s.order_date.max()), filters=dict(regions=regions, categories=categories, channels=channels), sales=s, full_sales=full, tables=tables)

def stage_kpi(b: dict) -> dict:
    """KPI Analyst: revenue, profit, growth, regional/marketing performance, customer metrics."""
    s, tables = b["sales"], b["tables"]
    b["kpis"] = ra.kpis(s); b["growth"] = ra.sales_growth(s); b["monthly"] = ra.monthly(s)
    b["pnl"] = pa.monthly_pnl(s, tables.get("marketing_campaigns"), tables.get("employees"))
    b["by_category"], b["by_region"], b["by_channel"] = sa.by_dimension(s, "category"), sa.by_dimension(s, "region_name"), sa.by_dimension(s, "channel")
    b["quarterly"], b["yearly"] = sa.quarterly_sales(s), sa.yearly_sales(s)
    b["product_table"] = pr.product_table(s); b["category_comparison"] = pr.category_comparison(s); b["discount_impact"] = pa.discount_impact(s)
    b["region_table"] = rg.region_table(s, tables.get("targets")); b["underperforming_regions"] = rg.underperformers(b["region_table"])
    b["rfm"] = ca.rfm(s); b["rfm_summary"] = ca.rfm_summary(b["rfm"]); b["clv"] = ca.clv(s); b["segments"] = ca.segment_summary(s)
    b["retention"] = ca.monthly_retention(s); b["new_vs_returning"] = ca.new_vs_returning(s); b["behaviour"] = ca.purchasing_behaviour(s)
    if "marketing_campaigns" in tables and "orders" in tables:
        b["campaigns"] = ma.campaign_performance(tables["marketing_campaigns"], tables["orders"], b["full_sales"]); b["campaign_channels"] = ma.channel_summary(b["campaigns"])
    if "inventory" in tables and "products" in tables:
        b["inventory"] = ia.shortage_risk(tables["inventory"], tables["products"], tables.get("suppliers")); b["turnover"] = ia.turnover(tables["inventory"], tables["products"])
    return b

def stage_anomalies(b: dict) -> dict:
    t = b["tables"]; b["anomalies"] = anomaly_detection.detect_all(b["sales"], t.get("inventory"), t.get("products")); return b

def stage_root_cause(b: dict) -> dict:
    wd = rca_months(b["monthly"], b.get("anomalies", pd.DataFrame())); b["root_cause"] = ra.explain_change(b["sales"], *wd) if wd else None; return b

def stage_predictions(b: dict) -> dict:
    s = b["sales"]
    try: b["forecast"] = forecasting.forecast_series(forecasting.monthly_series(s), 3)
    except Exception as e: b["errors"].append(f"forecast: {e}"); log.warning("forecast failed: %s", e)
    try: b["churn"] = churn_prediction.train_and_score(s)
    except Exception as e: b["errors"].append(f"churn: {e}"); log.warning("churn failed: %s", e)
    return b

def stage_recommendations(b: dict) -> dict:
    from agents.recommendation_agent import build_recommendations
    b["recommendations"] = build_recommendations(b); return b

def compute_bundle(tables, start=None, end=None, regions=None, categories=None, channels=None, include_ml: bool = True) -> dict:
    b = init_bundle(tables, start, end, regions, categories, channels)
    stage_kpi(b); stage_anomalies(b); stage_root_cause(b)
    if include_ml: stage_predictions(b)
    return stage_recommendations(b)
