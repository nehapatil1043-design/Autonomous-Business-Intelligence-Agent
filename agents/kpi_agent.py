"""Agent 5 – KPI Analyst."""
import numpy as np
from analytics.bundle import stage_kpi

def kpi_agent(state: dict) -> dict:
    b = stage_kpi(state["bundle"]); k = b["kpis"]
    if not all(np.isfinite(v) for v in k.values()): raise ValueError("Non-finite KPI value")
    ret = b["retention"].retention_rate.mean() if len(b["retention"]) else float("nan")
    camp = b.get("campaigns"); mk = {}
    if camp is not None and len(camp): mk = dict(total_spend=float(camp.spend.sum()), attributed_revenue=float(camp.attributed_revenue.sum()), blended_roas=float(camp.attributed_revenue.sum() / camp.spend.sum()), best_campaign=camp.iloc[0].campaign_name)
    return {"bundle": b, "kpis": dict(**k, **{f"growth_{x}": y for x, y in b["growth"].items()}, avg_monthly_retention=float(ret), top_region=b["by_region"].iloc[0].region_name, marketing=mk)}
