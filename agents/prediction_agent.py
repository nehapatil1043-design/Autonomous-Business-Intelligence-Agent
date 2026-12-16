"""Agent 8 – Predictive Analytics (forecast, churn, inventory shortage)."""
from analytics.bundle import stage_predictions

def prediction_agent(state: dict) -> dict:
    b = stage_predictions(state["bundle"]); p = {}
    if "forecast" in b:
        f = b["forecast"]; p["forecast"] = dict(model=f["model"], metrics=f["best_metrics"], next_3_months=f["forecast"].assign(month=f["forecast"].month.dt.strftime("%Y-%m")).to_dict("records"))
    if "churn" in b:
        c = b["churn"]; p["churn"] = dict(model=c["selected_model"], metrics=c["metrics"][c["selected_model"]], high_risk_customers=int((c["risk"].risk_band == "High").sum()))
    if "inventory" in b: p["inventory"] = {k: int(v) for k, v in b["inventory"].risk.value_counts().items()}
    if not p: raise ValueError("No predictive model could be fitted: " + "; ".join(b["errors"]))
    return {"bundle": b, "predictions": p}
