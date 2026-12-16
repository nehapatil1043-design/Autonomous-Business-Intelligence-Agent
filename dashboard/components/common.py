"""Shared dashboard helpers: caching, filters, KPI cards, styling, downloads."""
from __future__ import annotations
import pandas as pd
import plotly.express as px
import streamlit as st
from analytics.bundle import compute_bundle, stage_predictions, stage_recommendations
from utils.data_access import build_sales, load_tables

PALETTE = ["#1F3A5F", "#2A9D8F", "#E9A23B", "#C8553D", "#8D99AE", "#6C5B7B", "#3D8361"]
px.defaults.color_discrete_sequence = PALETTE; px.defaults.template = "plotly_white"
money = lambda v: f"${v:,.0f}"; pct = lambda v: "–" if pd.isna(v) else f"{v:.1%}"

CSS = """<style>
.block-container{padding-top:1.4rem}
div[data-testid="stMetric"]{background:#F5F8FC;border:1px solid #E2E8F0;border-left:5px solid #1F3A5F;padding:10px 14px;border-radius:8px}
div[data-testid="stMetricValue"]{font-size:1.55rem;color:#1F3A5F}
h1,h2,h3{color:#1F3A5F}
</style>"""

def style(): st.markdown(CSS, unsafe_allow_html=True)

def plot(fig, **kw):
    fig.update_layout(margin=dict(l=10, r=10, t=45, b=10), legend_title_text="", font=dict(size=12)); st.plotly_chart(fig, width="stretch", **kw)

def table(df: pd.DataFrame, name: str = "data", fmt: dict | None = None, height: int | None = None):
    st.dataframe(df.style.format(fmt or {}, na_rep="–") if fmt else df, width="stretch", hide_index=True, height=height or "content")
    st.download_button(f"⬇ Download {name}.csv", df.to_csv(index=False).encode(), f"{name}.csv", "text/csv", key=f"dl_{name}_{id(df)}")

def kpis(items: list[tuple]):
    cols = st.columns(len(items))
    for c, it in zip(cols, items): c.metric(it[0], it[1], it[2] if len(it) > 2 else None)

@st.cache_resource(show_spinner="Running analytics engine…")
def cached_bundle(_tables, key: str, start, end, regions, categories, channels):
    return compute_bundle(_tables, start, end, list(regions) or None, list(categories) or None, list(channels) or None, include_ml=False)

def ensure_ml(b: dict):
    if "forecast" not in b and "churn" not in b and not b.get("_ml_done"):
        with st.spinner("Training forecasting & churn models…"): stage_predictions(b); stage_recommendations(b); b["_ml_done"] = True
    return b

def sidebar_filters(tables, key) -> dict:
    s = build_sales(tables); st.sidebar.markdown("### Filters")
    lo, hi = s.order_date.min().date(), s.order_date.max().date()
    rng = st.sidebar.date_input("Date range", (lo, hi), min_value=lo, max_value=hi)
    start, end = (rng if isinstance(rng, (tuple, list)) and len(rng) == 2 else (lo, hi))
    reg = st.sidebar.multiselect("Region", sorted(s.region_name.dropna().unique())); cat = st.sidebar.multiselect("Category", sorted(s.category.dropna().unique()))
    ch = st.sidebar.multiselect("Channel", sorted(s.channel.dropna().unique()))
    return dict(start=pd.Timestamp(start), end=pd.Timestamp(end), regions=tuple(reg), categories=tuple(cat), channels=tuple(ch))

def get_context(tables, key="default") -> dict:
    f = sidebar_filters(tables, key)
    try: b = cached_bundle(tables, key, f["start"], f["end"], f["regions"], f["categories"], f["channels"])
    except ValueError as e: st.error(f"{e} Adjust the filters in the sidebar."); st.stop()
    return dict(tables=tables, bundle=b, filters=f, key=key)
