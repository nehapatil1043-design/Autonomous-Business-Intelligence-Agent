import plotly.express as px, streamlit as st
from analytics import sales_analysis as sa
from dashboard.components.common import plot, table, money

def render(ctx):
    b = ctx["bundle"]; s = b["sales"]; st.title("Sales Analytics")
    t1, t2, t3 = st.tabs(["Monthly", "Quarterly", "Yearly"])
    with t1: plot(px.line(sa.monthly_sales(s), x="order_month", y="revenue", markers=True, title="Monthly sales"))
    with t2: q = b["quarterly"]; plot(px.bar(q, x="period", y="revenue", title="Quarterly sales", text_auto=".2s"))
    with t3: y = b["yearly"]; plot(px.bar(y, x=y.year.astype(str), y=["revenue", "profit"], barmode="group", title="Yearly sales"))
    c1, c2, c3 = st.columns(3)
    with c1: plot(px.pie(b["by_category"], names="category", values="revenue", hole=.45, title="By category"))
    with c2: plot(px.bar(b["by_region"], x="revenue", y="region_name", orientation="h", title="By region").update_yaxes(categoryorder="total ascending"))
    with c3: plot(px.pie(b["by_channel"], names="channel", values="revenue", hole=.45, title="By channel"))
    a, c = st.columns(2); f = {"revenue": "${:,.0f}", "profit": "${:,.0f}"}
    with a: st.subheader("Top-performing products"); table(sa.top_products(s, 10)[["product_name", "category", "units", "revenue", "profit"]], "top_products", f)
    with c: st.subheader("Low-performing products"); table(sa.top_products(s, 10, ascending=True)[["product_name", "category", "units", "revenue", "profit"]], "low_products", f)
