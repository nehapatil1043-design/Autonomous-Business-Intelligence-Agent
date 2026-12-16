import plotly.express as px, streamlit as st
from dashboard.components.common import kpis, money, pct, plot, table

def render(ctx):
    b = ctx["bundle"]; st.title("Customer Analytics"); c = b["clv"]; bh = b["behaviour"]
    kpis([("Customers", f"{b['kpis']['total_customers']:,}"), ("Repeat-purchase rate", pct(bh["repeat_rate"])), ("Orders / customer", f"{bh['avg_orders_per_customer']:.1f}"), ("Est. annual churn", pct(c.attrs["annual_churn"])), ("Median predicted CLV", money(c.predicted_clv.median()))])
    a, d = st.columns(2)
    with a: plot(px.bar(b["segments"], x="segment", y="revenue", color="segment", title="Revenue by customer segment", text_auto=".2s"))
    with d:
        nv = b["new_vs_returning"].pivot(index="order_month", columns="type", values="customers").fillna(0).reset_index(); cols = [x for x in ["New", "Returning"] if x in nv]
        plot(px.area(nv, x="order_month", y=cols, title="New vs returning customers per month"))
    a, d = st.columns(2)
    with a: plot(px.line(b["retention"], x="order_month", y="retention_rate", markers=True, title="Month-to-month retention").update_yaxes(tickformat=".0%"))
    with d: plot(px.histogram(c[c.predicted_clv < c.predicted_clv.quantile(.99)], x="predicted_clv", nbins=40, title="Predicted customer lifetime value"))
    st.subheader("RFM segmentation"); r = b["rfm_summary"]
    plot(px.treemap(r, path=["segment_rfm"], values="total_revenue", color="avg_recency", color_continuous_scale="RdYlGn_r", title="Revenue by RFM segment (colour = avg recency, days)"))
    table(r, "rfm_segments", {"avg_recency": "{:.0f}", "avg_frequency": "{:.1f}", "avg_monetary": "${:,.0f}", "total_revenue": "${:,.0f}"})
    st.caption(f"CLV = AOV × orders/year × gross margin × expected lifetime ({c.attrs['lifetime_years']:.1f} yrs = 1 ÷ annual churn, capped 1–5). Purchasing day-of-week share: " + ", ".join(f"{k[:3]} {v:.0%}" for k, v in bh["weekday_share"].items()))
