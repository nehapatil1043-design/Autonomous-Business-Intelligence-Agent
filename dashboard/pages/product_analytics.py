import plotly.express as px, streamlit as st
from analytics.product_analysis import demand_trend
from dashboard.components.common import plot, table

def render(ctx):
    b = ctx["bundle"]; pt = b["product_table"]; st.title("Product Analytics"); f = {"revenue": "${:,.0f}", "profit": "${:,.0f}", "margin": "{:.1%}", "units": "{:,.0f}", "discount_rate": "{:.1%}"}
    a, c = st.columns(2)
    with a: st.subheader("Best-selling (units)"); table(pt.sort_values("units", ascending=False).head(10)[["product_name", "category", "units", "revenue", "profit"]], "best_selling", f)
    with c: st.subheader("Least-selling (units)"); table(pt.sort_values("units").head(10)[["product_name", "category", "units", "revenue", "profit"]], "least_selling", f)
    plot(px.scatter(pt, x="revenue", y="margin", size="units", color="category", hover_name="product_name", title="Product profitability: revenue vs margin (bubble = units)").update_yaxes(tickformat=".0%"))
    a, c = st.columns(2)
    with a: plot(px.bar(b["category_comparison"], x="category", y=["revenue", "profit"], barmode="group", title="Category comparison"))
    with c: plot(px.line(demand_trend(b["sales"]), x="order_month", y="units", color="category", title="Product demand by category (units)"))
    st.subheader("All products"); table(pt, "products", f, 380)
