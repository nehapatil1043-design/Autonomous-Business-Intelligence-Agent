import plotly.express as px, plotly.graph_objects as go, streamlit as st
from analytics.profitability_analysis import margin_by
from dashboard.components.common import kpis, money, pct, plot, table

def render(ctx):
    b = ctx["bundle"]; p = b["pnl"]; st.title("Financial Analytics")
    st.caption("Operating expenses = marketing spend (allocated across campaign days) + sales payroll. COGS comes from product unit costs.")
    kpis([("Revenue", money(p.revenue.sum())), ("COGS", money(p.cogs.sum())), ("Gross profit", money(p.gross_profit.sum())), ("Operating expenses", money(p.operating_expenses.sum())), ("Net profit", money(p.net_profit.sum()), pct(p.net_profit.sum() / p.revenue.sum()))])
    fig = go.Figure(); fig.add_scatter(x=p.order_month, y=p.gross_profit, name="Gross profit"); fig.add_scatter(x=p.order_month, y=p.net_profit, name="Net profit"); fig.add_scatter(x=p.order_month, y=p.operating_expenses, name="Operating expenses")
    fig.update_layout(title="Profit and expense trends", yaxis_tickprefix="$"); plot(fig)
    a, c = st.columns(2)
    with a: plot(px.line(p, x="order_month", y=["gross_margin", "net_margin"], title="Margin trends").update_yaxes(tickformat=".0%"))
    with c: plot(px.bar(p, x="order_month", y=["cogs", "marketing", "payroll"], title="Cost structure", barmode="stack").update_layout(yaxis_tickprefix="$"))
    st.subheader("Profitability comparison")
    dim = st.radio("Compare by", ["category", "channel", "region_name"], horizontal=True); mb = margin_by(b["sales"], dim)
    plot(px.bar(mb, x=dim, y="margin", color="profit", title=f"Gross margin by {dim}", text_auto=".1%")); table(mb, f"margin_by_{dim}", {"revenue": "${:,.0f}", "cogs": "${:,.0f}", "profit": "${:,.0f}", "margin": "{:.1%}", "discount_rate": "{:.1%}"})
    st.subheader("Monthly P&L"); table(p, "monthly_pnl", {c: "${:,.0f}" for c in ["revenue", "cogs", "gross_profit", "marketing", "payroll", "operating_expenses", "net_profit"]} | {"gross_margin": "{:.1%}", "net_margin": "{:.1%}"})
