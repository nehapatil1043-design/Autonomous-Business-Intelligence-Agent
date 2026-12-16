"""Deterministic, data-backed narrative text (used for executive summaries / conclusions; an LLM may only rephrase it)."""
from __future__ import annotations
import pandas as pd

def executive_summary(b: dict) -> list[str]:
    k, g = b["kpis"], b["growth"]; s0, s1 = b["period"]; out = []
    out.append(f"Between {s0:%d %b %Y} and {s1:%d %b %Y} the business generated ${k['total_revenue']:,.0f} in revenue and ${k['total_profit']:,.0f} gross profit ({k['profit_margin']:.1%} margin) from {k['total_orders']:,} orders and {k['total_customers']:,} customers (average order ${k['avg_order_value']:,.0f}).")
    if g.get("latest_month") and pd.notna(g.get("mom")):
        y = f" and {g['yoy']:+.1%} versus the same month last year" if pd.notna(g.get("yoy")) else ""
        out.append(f"Latest month ({g['latest_month']}) revenue changed {g['mom']:+.1%} month-over-month{y}.")
    bc, br = b["by_category"].iloc[0], b["by_region"].iloc[0]; wr = b["by_region"].iloc[-1]
    out.append(f"{bc['category']} is the largest category (${bc['revenue']:,.0f}); {br['region_name']} is the strongest region (${br['revenue']:,.0f}) and {wr['region_name']} the weakest (${wr['revenue']:,.0f}).")
    pnl = b["pnl"]
    if pnl.operating_expenses.sum() > 0: out.append(f"After marketing and payroll, net profit was ${pnl.net_profit.sum():,.0f} ({pnl.net_profit.sum()/pnl.revenue.sum():.1%} net margin).")
    a = b["anomalies"]
    if len(a): out.append(f"{int((a.severity == 'High').sum())} high-severity anomalies were detected, e.g. {a.iloc[0].explanation}")
    if "forecast" in b:
        f = b["forecast"]["forecast"]; out.append(f"Forecast revenue for the next 3 months is ${f.forecast.sum():,.0f} (model: {b['forecast']['model']}, back-test MAPE {b['forecast']['best_metrics']['MAPE']:.1%}).")
    if b["recommendations"]: out.append(f"Top recommendation: {b['recommendations'][0]['title']}.")
    return out

def conclusion(b: dict) -> str:
    n = len(b["recommendations"]); hi = sum(r["priority"] == "High" for r in b["recommendations"])
    return (f"The analysis shows a business with {b['kpis']['profit_margin']:.1%} gross margin. {n} data-backed recommendations were produced, {hi} of high priority. "
            "All figures derive from the loaded dataset; estimates are labelled with their assumptions and should be validated before major decisions.")

def root_cause_text(rc: dict | None) -> list[str]:
    if not rc: return ["No month-over-month decline larger than 5% was found in the selected period."]
    t = [f"Revenue moved from ${rc['revenue_a']:,.0f} ({rc['month_a']}) to ${rc['revenue_b']:,.0f} ({rc['month_b']}), a change of ${rc['delta']:,.0f} ({rc['pct']:+.1%}).",
         f"Order volume ({rc['orders_a']:,} → {rc['orders_b']:,}) explains ${rc['volume_effect']:,.0f}; average order value (${rc['aov_a']:,.0f} → ${rc['aov_b']:,.0f}) explains ${rc['aov_effect']:,.0f}."]
    for d, df in rc["drivers"].items():
        w = df.iloc[0] if rc["delta"] < 0 else df.iloc[-1]
        t.append(f"Largest {'negative' if rc['delta'] < 0 else 'positive'} {d.replace('_name','')} driver: {w.iloc[0]} (${w['delta']:,.0f}).")
    return t
