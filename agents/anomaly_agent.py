"""Agent 6 – Anomaly Detection."""
from analytics.bundle import stage_anomalies

def anomaly_agent(state: dict) -> dict:
    b = stage_anomalies(state["bundle"]); a = b["anomalies"]
    risks = [f"[{r.severity}] {r.type} – {r.entity} ({r.period}): {r.explanation}" for r in a[a.severity == "High"].head(8).itertuples()]
    return {"bundle": b, "anomalies": a, "business_risks": risks}
