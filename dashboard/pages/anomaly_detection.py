import plotly.graph_objects as go, plotly.express as px, streamlit as st, pandas as pd
from dashboard.components.common import kpis, money, plot, table

def render(ctx):
    b = ctx["bundle"]; a = b["anomalies"]; s = b["sales"]; st.title("Anomaly Detection")
    st.caption("Robust statistics (median/MAD, seasonality-adjusted via regional share) + Isolation Forest. Every flag carries an explanation.")
    kpis([("Total anomalies", len(a)), ("High severity", int((a.severity == "High").sum())), ("Revenue drops", int((a.direction == "drop").sum())), ("Spikes", int((a.direction == "spike").sum()))])
    d = s.groupby("order_date").net_revenue.sum().reset_index(); fig = go.Figure(); fig.add_scatter(x=d.order_date, y=d.net_revenue, name="Daily revenue", line=dict(color="#8D99AE", width=1))
    da = a[a.type == "Daily revenue"]
    if len(da): fig.add_scatter(x=pd.to_datetime(da.period), y=da.value, mode="markers", marker=dict(color="#C8553D", size=12, symbol="diamond"), name="Anomalous day", text=da.explanation)
    fig.update_layout(title="Daily revenue with flagged days", yaxis_tickprefix="$"); plot(fig)
    rm = s.groupby(["order_month", "region_name"]).net_revenue.sum().unstack(fill_value=0); share = rm.div(rm.sum(axis=1), axis=0)
    plot(px.imshow(share.T, aspect="auto", color_continuous_scale="RdBu", title="Region share of monthly revenue (sudden colour shifts = regional anomalies)"))
    typ = st.multiselect("Anomaly type", sorted(a.type.unique()), default=sorted(a.type.unique())); sev = st.multiselect("Severity", ["High", "Medium", "Low"], default=["High", "Medium", "Low"])
    v = a[a.type.isin(typ) & a.severity.isin(sev)]; st.subheader("Detected anomalies and explanations")
    table(v[["severity", "type", "entity", "period", "value", "expected", "explanation"]], "anomalies", {"value": "${:,.0f}", "expected": "${:,.0f}"}, 420)
    st.subheader("Potential business risks")
    for r in v[v.severity == "High"].head(8).itertuples(): st.error(f"**{r.type} – {r.entity} ({r.period})**: {r.explanation}")
