import plotly.express as px, streamlit as st
from dashboard.components.common import kpis, money, pct, plot, table

def render(ctx):
    b = ctx["bundle"]; st.title("Marketing Analytics")
    if "campaigns" not in b: st.info("Upload `marketing_campaigns` and `orders` to see marketing analytics."); return
    cp, ch = b["campaigns"], b["campaign_channels"]
    kpis([("Marketing spend", money(cp.spend.sum())), ("Attributed revenue", money(cp.attributed_revenue.sum())), ("Blended ROAS", f"{cp.attributed_revenue.sum()/cp.spend.sum():.1f}×"), ("Conversion rate (clicks→orders)", pct(cp.conversions.sum() / cp.clicks.sum())), ("New customers acquired", f"{int(cp.new_customers.sum()):,}")])
    a, c = st.columns(2)
    with a: plot(px.bar(cp.sort_values("roi"), x="roi", y="campaign_name", orientation="h", color=cp.sort_values("roi").roi > 0, color_discrete_map={True: "#2A9D8F", False: "#C8553D"}, title="Campaign ROI").update_layout(showlegend=False, yaxis_title=""))
    with c: plot(px.scatter(cp, x="spend", y="attributed_revenue", size="conversions", color="channel", hover_name="campaign_name", title="Spend vs attributed revenue"))
    a, c = st.columns(2)
    with a: plot(px.bar(ch, x="channel", y="roi", title="ROI by channel", text_auto=".0%"))
    with c: plot(px.bar(cp.dropna(subset=["cac"]), x="campaign_name", y="cac", title="Customer acquisition cost (new customers)").update_xaxes(tickangle=60))
    st.caption("ROI = (attributed gross profit − spend) ÷ spend · ROAS = attributed revenue ÷ spend · CAC = spend ÷ new customers whose first order was campaign-attributed.")
    table(cp[["campaign_name", "channel", "spend", "clicks", "conversions", "conversion_rate", "new_customers", "attributed_revenue", "roas", "roi", "cac"]], "campaigns",
          {"spend": "${:,.0f}", "attributed_revenue": "${:,.0f}", "conversion_rate": "{:.1%}", "roas": "{:.1f}×", "roi": "{:.0%}", "cac": "${:,.0f}"})
