"""Agent 7 – Business Intelligence. Root-cause analysis, period comparison, and cross-agent evidence linking."""
from __future__ import annotations
import pandas as pd
from analytics.bundle import stage_root_cause
from analytics import revenue_analysis as ra
from analytics.narrative import root_cause_text

def link_regional_drop(b: dict, region: str, month: str) -> list[str]:
    """Check *other* data sources for explanations of a regional drop: campaign coverage, stock-outs, order volume vs. basket size."""
    t = b["tables"]; notes = []
    rid = b["sales"].drop_duplicates("region_name").set_index("region_name").region_id.get(region)
    if "marketing_campaigns" in t and rid is not None:
        mc = t["marketing_campaigns"]; start, end = pd.Timestamp(month + "-01"), pd.Timestamp(month + "-01") + pd.offsets.MonthEnd(0)
        act = mc[(mc.start_date <= end) & (mc.end_date >= start) & (mc.region_id.isna() | (mc.region_id == rid))]
        notes.append(f"{len(act)} marketing campaign(s) covered {region} in {month}." if len(act) else f"No marketing campaign covered {region} in {month} – demand was unsupported by promotion.")
    if "inventory" in t:
        inv = t["inventory"]; so = inv[(inv.snapshot_date.dt.strftime("%Y-%m") == month) & (inv.stockout_flag == 1)]
        notes.append(f"{so.product_id.nunique()} product(s) had stock-outs company-wide in {month}." if len(so) else f"No stock-outs were recorded in {month}, so supply does not explain the drop.")
    s = b["sales"]; r = s[s.region_name == region]; cur, prev = r[r.order_month == month], r[r.order_month < month]
    if len(prev):
        pm = prev.groupby("order_month").order_id.nunique().mean(); cm = cur.order_id.nunique()
        notes.append(f"{region} order count was {cm:,} vs a prior monthly average of {pm:,.0f} ({cm/pm-1:+.0%}); average order value ${cur.net_revenue.sum()/max(cm,1):,.0f} vs ${prev.net_revenue.sum()/prev.order_id.nunique():,.0f}.")
    return notes

def bi_agent(state: dict) -> dict:
    b = stage_root_cause(state["bundle"]); s = b["sales"]; insights = []
    months = sorted(s.order_month.unique())
    if len(months) >= 6:
        cmp = ra.compare_periods(s, (f"{months[-6]}-01", f"{months[-4]}-28"), (f"{months[-3]}-01", f"{months[-1]}-28"))
        r = cmp["total_revenue"]; insights.append(f"Last 3 months vs the 3 before: revenue {r['change']:+.1%} (${r['a']:,.0f} → ${r['b']:,.0f}); margin {cmp['profit_margin']['a']:.1%} → {cmp['profit_margin']['b']:.1%}.")
        b["period_comparison"] = cmp
    insights += root_cause_text(b["root_cause"])
    a = b["anomalies"]; linked = {}
    for r in a[(a.type == "Regional revenue") & (a.direction == "drop")].head(3).itertuples():
        linked[f"{r.entity}:{r.period}"] = link_regional_drop(b, r.entity, r.period)
        insights.append(f"{r.entity} {r.period}: " + " ".join(linked[f"{r.entity}:{r.period}"]))
    tg = b["region_table"]
    if "attainment" in tg: w = tg.sort_values("attainment").iloc[0]; insights.append(f"Lowest target attainment: {w.region_name} at {w.attainment:.1%}.")
    b["linked_findings"] = linked
    return {"bundle": b, "insights": insights, "root_cause": b["root_cause"]}
