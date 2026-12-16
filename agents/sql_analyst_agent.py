"""Agent 4 – SQL Analyst. Natural language → validated read-only SQL → result.
LLM mode: schema-grounded generation with validation feedback loop (max 2 repairs). Local mode: a library of vetted query templates.
The LLM never touches the database directly: every statement passes utils.sql_guard first."""
from __future__ import annotations
import re
import pandas as pd
from database.connection import get_engine, schema_description
from utils.llm import chat_json, llm_available
from utils.sql_guard import execute_readonly, validate_sql, UnsafeSQLError, ALLOWED_TABLES
from utils.logger import get_logger
log = get_logger("sql_agent")

TEMPLATES = [  # (regex, name, sql, explanation)
 (r"total revenue|how much revenue|overall revenue", "total_revenue", "SELECT ROUND(SUM(net_revenue),2) AS total_revenue, ROUND(SUM(profit),2) AS total_profit, COUNT(DISTINCT order_id) AS orders FROM sales", "Sums net revenue and profit across all completed sales."),
 (r"(highest|top|best|most).*(profit)|profit.*(products?)", "top_products_profit", "SELECT product_name, category, ROUND(profit,2) AS profit, ROUND(revenue,2) AS revenue, ROUND(margin*100,1) AS margin_pct FROM v_product_performance ORDER BY profit DESC LIMIT 10", "Ranks products by total gross profit using the product performance view."),
 (r"(lowest|worst|weakest|least).*(region)|region.*(lowest|worst)", "lowest_region", "SELECT region_name, ROUND(revenue,2) AS revenue, ROUND(profit,2) AS profit, orders FROM v_region_performance ORDER BY revenue ASC LIMIT 8", "Orders regions from lowest to highest revenue."),
 (r"(best|top|highest).*(region)", "top_region", "SELECT region_name, ROUND(revenue,2) AS revenue, ROUND(profit,2) AS profit, orders FROM v_region_performance ORDER BY revenue DESC LIMIT 8", "Orders regions from highest to lowest revenue."),
 (r"campaign", "best_campaign", "SELECT campaign_name, channel, ROUND(spend,0) AS spend, ROUND(attributed_revenue,0) AS attributed_revenue, ROUND(roi,2) AS roi FROM v_campaign_performance ORDER BY roi DESC LIMIT 10", "Ranks campaigns by ROI = (attributed gross profit − spend) ÷ spend."),
 (r"month|trend|over time", "monthly_revenue", "SELECT order_month, ROUND(revenue,2) AS revenue, ROUND(gross_profit,2) AS gross_profit, orders FROM v_monthly_revenue ORDER BY order_month", "Revenue, gross profit and orders by month."),
 (r"categor", "by_category", "SELECT category, ROUND(SUM(net_revenue),2) AS revenue, ROUND(SUM(profit),2) AS profit FROM sales GROUP BY category ORDER BY revenue DESC", "Revenue and profit by product category."),
 (r"channel", "by_channel", "SELECT channel, ROUND(SUM(net_revenue),2) AS revenue, COUNT(DISTINCT order_id) AS orders FROM sales GROUP BY channel ORDER BY revenue DESC", "Revenue and orders by sales channel."),
 (r"customer", "top_customers", "SELECT customer_id, segment, orders, ROUND(revenue,2) AS revenue, ROUND(profit,2) AS profit FROM v_customer_summary ORDER BY revenue DESC LIMIT 10", "Top customers by revenue."),
 (r"average order|aov", "aov", "SELECT ROUND(SUM(net_revenue)*1.0/COUNT(DISTINCT order_id),2) AS avg_order_value FROM sales", "Average order value = revenue ÷ distinct orders."),
]

def _dialect(engine): return "postgres" if engine.dialect.name == "postgresql" else "sqlite"

def generate_sql(question: str, engine=None) -> dict:
    engine = engine or get_engine(); q = question.lower()
    if llm_available():
        sys = ("You are a senior analyst writing ONE read-only SQL SELECT statement for " + engine.dialect.name + ". Use only these tables/views:\n" + schema_description(engine, sorted(ALLOWED_TABLES)) +
               "\nsales.net_revenue is revenue, sales.profit is gross profit, order_month is 'YYYY-MM'. Respond as JSON: {\"sql\": \"...\", \"explanation\": \"...\"}. Never modify data.")
        feedback = ""
        for attempt in range(3):
            r = chat_json(sys, question + feedback)
            if r and r.get("sql"):
                try:
                    validate_sql(r["sql"], dialect=_dialect(engine)); return dict(sql=r["sql"].strip().rstrip(";"), explanation=r.get("explanation", ""), source="llm")
                except UnsafeSQLError as e: feedback = f"\nYour previous SQL was rejected: {e}. Fix it."
    for pat, name, sql, expl in TEMPLATES:
        if re.search(pat, q): return dict(sql=sql, explanation=expl, source=f"template:{name}")
    return dict(sql=None, explanation="No matching query template; configure OPENAI_API_KEY for free-form SQL generation.", source="none")

def run_question(question: str, engine=None) -> dict:
    engine = engine or get_engine(); g = generate_sql(question, engine)
    if not g["sql"]: return dict(g, data=pd.DataFrame(), error=g["explanation"])
    try: return dict(g, data=execute_readonly(g["sql"], engine), error=None)
    except Exception as e: log.warning("SQL failed: %s", e); return dict(g, data=pd.DataFrame(), error=str(e))

def sql_agent(state: dict) -> dict:
    """LangGraph node: runs a standard set of analytical questions against the database (if one is available) and records results."""
    engine = state.get("engine") or get_engine(); res = {}
    for key, q in {"total_revenue": "What is our total revenue?", "top_products": "Which products generate the highest profit?", "lowest_region": "Which region has the lowest sales?", "campaigns": "Which campaign performed best?"}.items():
        r = run_question(q, engine); res[key] = dict(sql=r["sql"], explanation=r["explanation"], rows=len(r["data"]), error=r["error"], preview=r["data"].head(5).to_dict("records"))
    return {"sql_results": res}
