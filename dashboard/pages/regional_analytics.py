import plotly.express as px, streamlit as st
from analytics.regional_analysis import regional_monthly
from dashboard.components.common import plot, table

def render(ctx):
    b = ctx["bundle"]; rt = b["region_table"]; st.title("Regional Analytics")
    a, c = st.columns(2)
    with a: plot(px.bar(rt, x="region_name", y="revenue", title="Region-wise revenue", text_auto=".2s"))
    with c: plot(px.bar(rt, x="region_name", y="profit", title="Region-wise profit", text_auto=".2s", color_discrete_sequence=["#2A9D8F"]))
    a, c = st.columns(2)
    with a: plot(px.bar(rt, x="region_name", y="growth", title="Regional growth (last 6 months vs prior 6)").update_yaxes(tickformat=".0%"))
    with c:
        if "attainment" in rt: plot(px.bar(rt, x="region_name", y="attainment", title="Target attainment", color="attainment", color_continuous_scale="RdYlGn", range_color=[.9, 1.05]).add_hline(y=1, line_dash="dash").update_yaxes(tickformat=".0%"))
    piv = regional_monthly(b["sales"]).pivot(index="region_name", columns="order_month", values="net_revenue").fillna(0)
    plot(px.imshow(piv, aspect="auto", color_continuous_scale="Blues", title="Revenue heat-map: region × month"))
    st.subheader("Underperforming regions"); u = b["underperforming_regions"]
    if u.empty: st.success("No region is below target or lagging growth.")
    else: st.warning(f"{len(u)} region(s) flagged (attainment < 97% or growth well below the median).")
    f = {"revenue": "${:,.0f}", "profit": "${:,.0f}", "margin": "{:.1%}", "aov": "${:,.0f}", "growth": "{:+.1%}", "target": "${:,.0f}", "attainment": "{:.1%}"}
    if not u.empty: table(u, "underperforming_regions", f)
    st.subheader("All regions"); table(rt, "regions", f)
