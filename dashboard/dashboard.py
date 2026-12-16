"""Streamlit entry point.   streamlit run dashboard/dashboard.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import streamlit as st
st.set_page_config(page_title="Autonomous BI Agent", page_icon="📊", layout="wide")
from agents.data_cleaning_agent import clean_all
from agents.data_collection_agent import can_analyse, profile, read_file
from dashboard.components import common
from dashboard.pages import (ai_business_analyst, anomaly_detection, customer_analytics, data_agents, executive_overview, financial_analytics, inventory_analytics,
                             marketing_analytics, predictive_analytics, product_analytics, regional_analytics, reports_center, sales_analytics)
from utils.config import COMPANY_NAME, DATA_DISCLAIMER
from utils.data_access import load_tables, parse_dates

common.style()
st.sidebar.title("📊 BI Agent"); st.sidebar.caption(COMPANY_NAME)
with st.sidebar.expander("📁 Dataset upload"):
    ups = st.file_uploader("CSV / Excel (named after tables, e.g. sales.csv, or one workbook with table-named sheets)", type=["csv", "xlsx", "xls"], accept_multiple_files=True)
    if ups and st.button("Load & clean uploaded data"):
        try:
            tabs = {}
            for u in ups: tabs.update(read_file(u.name, u.getvalue()))
            if not can_analyse(tabs): st.error("Need `sales`, or `orders` + `order_items` + `products` with the required columns.")
            else:
                cleaned, rep = clean_all(tabs); st.session_state.update(tables=parse_dates(cleaned), ds_key=f"upload_{hash(tuple(u.name for u in ups))}", clean_rep=rep); st.success(f"Loaded {len(cleaned)} tables; issues fixed: {sum(sum(r['issues'].values()) for r in rep.values())}")
        except Exception as e: st.error(f"Upload failed: {e}")
    if "tables" in st.session_state and st.button("Reset to sample dataset"):
        for k in ("tables", "ds_key", "clean_rep"): st.session_state.pop(k, None); st.rerun()
tables = st.session_state.get("tables") or load_tables(); key = st.session_state.get("ds_key", "sample")
st.sidebar.success("Active: " + ("uploaded data" if "tables" in st.session_state else "synthetic sample")); st.sidebar.caption(DATA_DISCLAIMER)
ctx = common.get_context(tables, key)

def page(mod, title, icon, path, default=False):
    return st.Page(lambda m=mod: m.render(ctx), title=title, icon=icon, url_path=path, default=default)
nav = st.navigation([page(executive_overview, "Executive Overview", "🏠", "overview", True), page(sales_analytics, "Sales Analytics", "💰", "sales"), page(financial_analytics, "Financial Analytics", "🏦", "financial"),
                     page(customer_analytics, "Customer Analytics", "👥", "customers"), page(product_analytics, "Product Analytics", "📦", "products"), page(regional_analytics, "Regional Analytics", "🌎", "regions"),
                     page(marketing_analytics, "Marketing Analytics", "📣", "marketing"), page(inventory_analytics, "Inventory Analytics", "🏭", "inventory"), page(predictive_analytics, "Predictive Analytics", "🔮", "predictive"),
                     page(anomaly_detection, "Anomaly Detection", "🚨", "anomalies"), page(ai_business_analyst, "AI Business Analyst", "🤖", "analyst"), page(reports_center, "Reports Center", "📄", "reports"),
                     page(data_agents, "Data & Agents", "⚙️", "agents")])
nav.run()
