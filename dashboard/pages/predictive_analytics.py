import plotly.graph_objects as go, plotly.express as px, streamlit as st
from dashboard.components.common import ensure_ml, kpis, money, pct, plot, table

def render(ctx):
    b = ensure_ml(ctx["bundle"]); st.title("Predictive Analytics")
    for e in b["errors"]: st.warning(e)
    if "forecast" in b:
        f = b["forecast"]; fc, h = f["forecast"], f["history"]; st.subheader("Revenue forecast (next 3 months)")
        fig = go.Figure(); fig.add_scatter(x=h.month, y=h.actual, name="Actual", line=dict(color="#1F3A5F", width=3)); fig.add_scatter(x=fc.month, y=fc.forecast, name="Forecast", line=dict(color="#E9A23B", width=3), mode="lines+markers")
        fig.add_scatter(x=list(fc.month) + list(fc.month[::-1]), y=list(fc.upper) + list(fc.lower[::-1]), fill="toself", fillcolor="rgba(233,162,59,.2)", line=dict(width=0), name="≈80% interval"); fig.update_layout(yaxis_tickprefix="$"); plot(fig)
        m = f["best_metrics"]; kpis([("Selected model", f["model"]), ("Forecast total (3m)", money(fc.forecast.sum())), ("Hold-out MAPE", pct(m["MAPE"])), ("Hold-out MAE", money(m["MAE"]))])
        st.caption(f"Model chosen on a {f['holdout_months']}-month hold-out. {f['limitation']}"); table(f["backtest"], "forecast_backtest", {"MAE": "${:,.0f}", "RMSE": "${:,.0f}", "MAPE": "{:.1%}"})
    if "churn" in b:
        c = b["churn"]; r = c["risk"]; m = c["metrics"][c["selected_model"]]; st.subheader("Customer churn risk")
        kpis([("High-risk customers", int((r.risk_band == "High").sum())), ("Medium-risk", int((r.risk_band == "Medium").sum())), ("Model", c["selected_model"]), ("AUC (time hold-out)", f"{m['AUC']:.2f}"), ("Precision / Recall", f"{m['precision']:.2f} / {m['recall']:.2f}")])
        a, d = st.columns(2)
        with a: plot(px.histogram(r, x="churn_probability", color="risk_band", nbins=30, title="Churn probability distribution", color_discrete_map={"Low": "#2A9D8F", "Medium": "#E9A23B", "High": "#C8553D"}))
        with d: plot(px.bar(c["importance"], x="importance", y="feature", orientation="h", title="What drives churn risk").update_yaxes(categoryorder="total ascending"))
        table(r.head(50)[["customer_id", "churn_probability", "risk_band", "recency", "frequency", "monetary"]], "churn_risk", {"churn_probability": "{:.1%}", "monetary": "${:,.0f}"}); st.caption(c["limitation"] + " Compare models: " + "; ".join(f"{k} AUC {v['AUC']:.2f}" for k, v in c["metrics"].items()))
    if "inventory" in b:
        inv = b["inventory"]; st.subheader("Inventory demand predictions & shortages"); table(inv[inv.risk.isin(["High", "Stocked out"])][["product_name", "stock_on_hand", "forecast_units", "seasonal_factor", "months_of_cover", "risk"]], "predicted_shortages", {"forecast_units": "{:,.0f}", "seasonal_factor": "{:.2f}", "months_of_cover": "{:.1f}"})
