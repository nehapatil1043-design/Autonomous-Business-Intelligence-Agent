import plotly.express as px, streamlit as st
from dashboard.components.common import kpis, money, plot, table

def render(ctx):
    b = ctx["bundle"]; st.title("Inventory Analytics")
    if "inventory" not in b: st.info("Upload the `inventory` and `products` tables."); return
    inv, inv_t = b["inventory"], ctx["tables"]["inventory"]
    kpis([("Inventory value (cost)", money(inv.inventory_value.sum())), ("Units on hand", f"{int(inv.stock_on_hand.sum()):,}"), ("Low-stock products", int(inv.low_stock.sum())), ("Stocked out", int((inv.risk == 'Stocked out').sum())), ("Shortage risk (High)", int((inv.risk == 'High').sum()))])
    a, c = st.columns(2)
    with a: plot(px.bar(inv.groupby("category").stock_on_hand.sum().reset_index(), x="category", y="stock_on_hand", title="Current stock by category"))
    with c: plot(px.pie(inv, names="risk", title="Shortage-risk distribution", hole=.45, color="risk", color_discrete_map={"Low": "#2A9D8F", "Medium": "#E9A23B", "High": "#C8553D", "Stocked out": "#7B1E1E"}))
    d = inv_t.groupby("snapshot_date")[["units_sold", "units_received", "stock_on_hand"]].sum().reset_index(); plot(px.line(d, x="snapshot_date", y=["units_sold", "units_received", "stock_on_hand"], title="Demand and stock levels over time"))
    st.subheader("Potential stock shortages (forecast demand vs stock vs lead time)"); r = inv[inv.risk != "Low"]
    table(r[["product_name", "category", "stock_on_hand", "reorder_level", "forecast_units", "months_of_cover", "lead_time_days", "risk"]], "shortage_risk", {"forecast_units": "{:,.0f}", "months_of_cover": "{:.1f}"})
    st.subheader("Inventory turnover (annualised, last 6 months)"); table(b["turnover"].head(15)[["product_name", "category", "avg_stock", "turnover_annualised"]], "turnover", {"avg_stock": "{:,.0f}", "turnover_annualised": "{:.1f}×"})
