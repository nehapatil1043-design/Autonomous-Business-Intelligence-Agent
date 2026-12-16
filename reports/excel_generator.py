"""Excel reports with OpenPyXL: formatted tables, number formats, charts."""
from __future__ import annotations
from pathlib import Path
import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
from openpyxl.utils import get_column_letter
from analytics import narrative as nv
from analytics.product_analysis import abc_classification
from analytics.profitability_analysis import margin_by
from utils.config import COMPANY_NAME, DATA_DISCLAIMER

HDR = PatternFill("solid", fgColor="1F3A5F"); BAND = PatternFill("solid", fgColor="EEF2F7"); THIN = Side(style="thin", color="CCCCCC")
PCT = ("margin", "rate", "growth", "roi", "share", "attainment", "probability", "retention", "ctr")
MONEY = ("revenue", "profit", "cogs", "spend", "cost", "value", "pnl", "payroll", "marketing", "expenses", "aov", "monetary", "forecast", "lower", "upper", "budget", "target", "mae", "rmse", "clv", "cac", "est_impact", "impact", "discount")

def _fmt(col: str, s: pd.Series) -> str | None:
    c = col.lower()
    if pd.api.types.is_datetime64_any_dtype(s): return "yyyy-mm-dd"
    if not pd.api.types.is_numeric_dtype(s): return None
    if any(k in c for k in PCT) or c == "mape": return "0.0%"
    if any(k in c for k in MONEY) and "per" not in c: return '"$"#,##0'
    return "#,##0.0" if s.dropna().astype(float).mod(1).ne(0).any() else "#,##0"

def put_title(ws, text, row=1, size=14):
    ws.cell(row, 1, text).font = Font(bold=True, size=size, color="1F3A5F"); return row + 1

def put_df(ws, df: pd.DataFrame, row: int, title: str | None = None, max_rows: int = 5000) -> tuple[int, int]:
    """Writes df at `row`; returns (header_row, last_row)."""
    if title: row = put_title(ws, title, row, 11)
    df = df.head(max_rows).copy()
    for j, c in enumerate(df.columns, 1):
        x = ws.cell(row, j, str(c).replace("_", " ").title()); x.font = Font(bold=True, color="FFFFFF"); x.fill = HDR; x.alignment = Alignment(horizontal="center", wrap_text=True)
    fmts = {c: _fmt(c, df[c]) for c in df.columns}
    for i, rec in enumerate(df.itertuples(index=False), 1):
        for j, (c, v) in enumerate(zip(df.columns, rec), 1):
            if isinstance(v, pd.Timestamp): v = v.to_pydatetime()
            elif pd.isna(v) if not isinstance(v, (list, dict)) else False: v = None
            elif hasattr(v, "item"): v = v.item()
            elif not isinstance(v, (int, float, str, bool, type(None))) and not hasattr(v, "year"): v = str(v)
            x = ws.cell(row + i, j, v)
            if fmts[c]: x.number_format = fmts[c]
            if i % 2 == 0: x.fill = BAND
            x.border = Border(bottom=THIN)
    for j, c in enumerate(df.columns, 1):
        w = max([len(str(c))] + [len(str(v)) for v in df[c].head(200)]) + 3; cur = ws.column_dimensions[get_column_letter(j)].width or 8
        ws.column_dimensions[get_column_letter(j)].width = min(max(cur, w), 55)
    return row, row + len(df)

def _chart(ws, kind, hdr, last, cat_col, val_cols, anchor, title, ytitle=None):
    ch = LineChart() if kind == "line" else BarChart()
    if kind == "bar": ch.type = "bar"
    ch.title, ch.height, ch.width = title, 8, 17
    for vc in val_cols: ch.add_data(Reference(ws, min_col=vc, min_row=hdr, max_row=last), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=cat_col, min_row=hdr + 1, max_row=last)); ws.add_chart(ch, anchor)

def sheet(wb, name):
    ws = wb.create_sheet(name); ws.sheet_view.showGridLines = False; return ws

def build_sheets(wb, b: dict, which: list[str]):
    k, s = b["kpis"], b["sales"]
    if "Executive Summary" in which:
        ws = sheet(wb, "Executive Summary"); r = put_title(ws, f"{COMPANY_NAME} – Executive Summary", 1, 16)
        ws.cell(r, 1, DATA_DISCLAIMER).font = Font(italic=True, color="888888"); r += 1
        ws.cell(r, 1, f"Period: {b['period'][0]:%Y-%m-%d} to {b['period'][1]:%Y-%m-%d}"); r += 2
        kp = pd.DataFrame([("Total revenue", k["total_revenue"]), ("Gross profit", k["total_profit"]), ("Gross margin", k["profit_margin"]), ("Orders", k["total_orders"]), ("Customers", k["total_customers"]),
                           ("Average order value", k["avg_order_value"]), ("Units sold", k["units_sold"]), ("Discount rate", k["discount_rate"])], columns=["KPI", "Value"])
        h, l = put_df(ws, kp, r, "Key performance indicators")
        for i, (n, v) in enumerate(kp.values, 1): ws.cell(h + i, 2).number_format = '"$"#,##0' if n in ("Total revenue", "Gross profit", "Average order value") else "0.0%" if "margin" in n.lower() or "rate" in n.lower() else "#,##0"
        r = l + 2; ws.cell(r, 1, "Key findings").font = Font(bold=True, size=11, color="1F3A5F")
        for i, t in enumerate(nv.executive_summary(b), 1): ws.cell(r + i, 1, f"• {t}").alignment = Alignment(wrap_text=False)
        ws.column_dimensions["A"].width = 28
    if "Sales Analysis" in which:
        ws = sheet(wb, "Sales Analysis"); h, l = put_df(ws, b["by_region"][["region_name", "revenue", "profit", "orders", "units"]], 1, "Sales by region")
        _chart(ws, "bar", h, l, 1, [2], "H2", "Revenue by region")
        r = l + 3; put_df(ws, b["by_category"][["category", "revenue", "profit", "orders", "units"]], r, "Sales by category"); r += len(b["by_category"]) + 4
        put_df(ws, b["by_channel"][["channel", "revenue", "profit", "orders", "units"]], r, "Sales by channel"); r += len(b["by_channel"]) + 4; put_df(ws, b["quarterly"][["period", "revenue", "profit", "orders"]], r, "Quarterly sales")
    if "Revenue Analysis" in which:
        ws = sheet(wb, "Revenue Analysis"); m = b["monthly"][["order_month", "revenue", "profit", "orders", "customers", "mom_growth", "yoy_growth"]]
        h, l = put_df(ws, m, 1, "Monthly revenue with growth rates"); _chart(ws, "line", h, l, 1, [2, 3], "I2", "Monthly revenue and gross profit")
    if "Profit Analysis" in which:
        ws = sheet(wb, "Profit Analysis"); h, l = put_df(ws, b["pnl"], 1, "Monthly P&L (operating expenses = marketing + payroll)"); _chart(ws, "line", h, l, 1, [4, 9], f"A{l + 3}", "Gross vs net profit")
        put_df(ws, margin_by(s, "category")[["category", "revenue", "profit", "margin", "discount_rate"]], l + 22, "Margin by category"); 
    if "Customer Analysis" in which:
        ws = sheet(wb, "Customer Analysis"); h, l = put_df(ws, b["segments"], 1, "Customer segments"); h2, l2 = put_df(ws, b["rfm_summary"], l + 3, "RFM segments")
        r = l2 + 3; put_df(ws, b["retention"], r, "Monthly retention"); put_df(ws, b["clv"].sort_values("predicted_clv", ascending=False)[["customer_id", "orders", "revenue", "profit", "aov", "orders_per_year", "predicted_clv"]], r + len(b["retention"]) + 4, "Top 200 customers by predicted CLV", 200)
    if "Product Analysis" in which:
        ws = sheet(wb, "Product Analysis"); pt = abc_classification(b["product_table"]); pt["abc"] = pt.abc.astype(str)
        h, l = put_df(ws, pt[["product_name", "category", "units", "revenue", "profit", "margin", "discount_rate", "abc"]], 1, "Product performance (ABC by revenue)"); _chart(ws, "bar", h, h + 10, 1, [4], "K2", "Top 10 products by revenue")
    if "Regional Analysis" in which:
        ws = sheet(wb, "Regional Analysis"); rt = b["region_table"]; h, l = put_df(ws, rt, 1, "Regional performance"); _chart(ws, "bar", h, l, 1, [2, 3], f"A{l + 3}", "Revenue and profit by region")
    if "Marketing Analysis" in which and "campaigns" in b:
        ws = sheet(wb, "Marketing Analysis"); cp = b["campaigns"][["campaign_name", "channel", "spend", "impressions", "clicks", "conversions", "attributed_revenue", "attributed_profit", "new_customers", "ctr", "conversion_rate", "roas", "roi", "cac"]]
        h, l = put_df(ws, cp, 1, "Campaign performance"); put_df(ws, b["campaign_channels"], l + 3, "Channel summary")
    if "Inventory Analysis" in which and "inventory" in b:
        ws = sheet(wb, "Inventory Analysis"); put_df(ws, b["inventory"][["product_name", "category", "stock_on_hand", "reorder_level", "forecast_units", "months_of_cover", "lead_time_days", "risk", "inventory_value"]], 1, "Stock position & shortage risk")
    if "Predictions" in which:
        ws = sheet(wb, "Predictions"); r = 1; hist_df = None
        if "forecast" in b:
            f = b["forecast"]; fc = f["forecast"].copy(); fc["month"] = fc.month.dt.strftime("%Y-%m")
            h, l = put_df(ws, fc, r, f"Revenue forecast (model: {f['model']})"); r = l + 2; put_df(ws, f["backtest"], r, "Model back-test (hold-out)"); r += len(f["backtest"]) + 4
            hist_df = f["history"].assign(month=f["history"].month.dt.strftime("%Y-%m"))
        if "churn" in b:
            c = b["churn"]; mm = pd.DataFrame(c["metrics"]).T.reset_index().rename(columns={"index": "model"}); h, l = put_df(ws, mm, r, f"Churn model evaluation (temporal hold-out; selected: {c['selected_model']})"); r = l + 3
            h, l = put_df(ws, c["risk"].head(200)[["customer_id", "churn_probability", "risk_band", "recency", "frequency", "monetary"]].assign(risk_band=lambda d: d.risk_band.astype(str)), r, "Customers at highest churn risk (top 200)", 200); r = l + 3
        if hist_df is not None:
            h3, l3 = put_df(ws, hist_df, r, "Monthly revenue history (chart source)"); _chart(ws, "line", h3, l3, 1, [2], "G2", "Monthly revenue history")
    if "Recommendations" in which:
        ws = sheet(wb, "Recommendations"); df = pd.DataFrame([dict(priority=r["priority"], recommendation=r["title"], action=r["action"], evidence="; ".join(r["evidence"][:3]), est_impact=r["est_impact"], impact_basis=r["impact_basis"], confidence=r["confidence"]) for r in b["recommendations"]])
        put_df(ws, df, 1, "Prioritised recommendations"); ws.column_dimensions["B"].width = 45; ws.column_dimensions["C"].width = 60; ws.column_dimensions["D"].width = 70; ws.column_dimensions["F"].width = 60
    if "Anomalies" in which:
        ws = sheet(wb, "Anomalies"); put_df(ws, b["anomalies"], 1, "Detected anomalies"); ws.column_dimensions["I"].width = 90

ALL_SHEETS = ["Executive Summary", "Sales Analysis", "Revenue Analysis", "Profit Analysis", "Customer Analysis", "Product Analysis", "Regional Analysis", "Marketing Analysis", "Inventory Analysis", "Predictions", "Recommendations", "Anomalies"]

def build_excel(path: Path, sheets: list[str], b: dict) -> Path:
    wb = Workbook(); wb.remove(wb.active); build_sheets(wb, b, [x for x in ALL_SHEETS if x in sheets])
    for ws in wb.worksheets:
        ws.freeze_panes = None; ws.sheet_properties.tabColor = "1F3A5F"
    path.parent.mkdir(parents=True, exist_ok=True); wb.save(path); return path
