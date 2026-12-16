import plotly.graph_objects as go, streamlit as st
from analytics.narrative import executive_summary
from dashboard.components.common import kpis, money, pct, plot

def render(ctx):
    b = ctx["bundle"]; k, g = b["kpis"], b["growth"]; st.title("Executive Overview")
    kpis([("Total revenue", money(k["total_revenue"])), ("Gross profit", money(k["total_profit"])), ("Profit margin", pct(k["profit_margin"])), ("Orders", f"{k['total_orders']:,}")])
    kpis([("Customers", f"{k['total_customers']:,}"), ("Avg order value", money(k["avg_order_value"])), ("Revenue MoM", pct(g["mom"]), pct(g["mom"]) if g["mom"] == g["mom"] else None), ("Revenue YoY", pct(g["yoy"]))])
    m = b["monthly"]; fig = go.Figure()
    fig.add_bar(x=m.order_month, y=m.revenue, name="Revenue", marker_color="#1F3A5F"); fig.add_scatter(x=m.order_month, y=m.profit, name="Gross profit", line=dict(color="#2A9D8F", width=3))
    fig.update_layout(title="Revenue & gross profit trend", yaxis_tickprefix="$"); plot(fig)
    a, c = st.columns([3, 2])
    with a:
        st.subheader("Business performance summary")
        for t in executive_summary(b): st.markdown(f"- {t}")
    with c:
        st.subheader("Top priorities")
        for r in b["recommendations"][:4]: st.markdown(f"**{r['priority']}** · {r['title']}" + (f"  \n_Est. impact {money(r['est_impact'])}_" if r["est_impact"] else ""))
