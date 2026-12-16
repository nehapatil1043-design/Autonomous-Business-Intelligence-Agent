"""PDF reports with ReportLab. Sections are small functions returning flowables; each report type is an ordered list of sections."""
from __future__ import annotations
from datetime import datetime
from pathlib import Path
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import CondPageBreak, BaseDocTemplate, Frame, Image, PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether
from analytics import narrative as nv
from reports import charts
from utils.config import COMPANY_NAME, DATA_DISCLAIMER

NAVY, TEAL, LIGHT = colors.HexColor("#1F3A5F"), colors.HexColor("#2A9D8F"), colors.HexColor("#EEF2F7")
SS = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=SS["Heading1"], textColor=NAVY, fontSize=16, spaceBefore=6, spaceAfter=6)
H2 = ParagraphStyle("H2", parent=SS["Heading2"], textColor=TEAL, fontSize=12, spaceBefore=8, spaceAfter=4)
BODY = ParagraphStyle("B", parent=SS["BodyText"], fontSize=9.2, leading=13)
SMALL = ParagraphStyle("S", parent=BODY, fontSize=7.6, leading=10, textColor=colors.HexColor("#555555"))
CELL = ParagraphStyle("C", parent=BODY, fontSize=7.4, leading=9)
money = lambda v: f"${v:,.0f}"; pct = lambda v: "–" if pd.isna(v) else f"{v:.1%}"

def table(df: pd.DataFrame, fmt: dict | None = None, widths=None, max_rows=15):
    fmt = fmt or {}; df = df.head(max_rows)
    data = [[Paragraph(f"<b>{c}</b>", ParagraphStyle("h", parent=CELL, textColor=colors.white)) for c in df.columns]]
    def show(c, v):
        if pd.isna(v): return "–"
        if c in fmt: return fmt[c](v)
        if isinstance(v, float): return f"{int(v)}" if v.is_integer() else f"{v:,.2f}"
        return v
    for _, r in df.iterrows(): data.append([Paragraph(str(show(c, r[c])), CELL) for c in df.columns])
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), NAVY), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]), ("GRID", (0, 0), (-1, -1), .25, colors.HexColor("#CCCCCC")),
                           ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)])); return t

def img(buf, w=17): return Image(buf, width=w * cm, height=w * cm * 0.395)
def bullets(items): return [Paragraph(f"• {i}", BODY) for i in items]

# ---------------- sections ----------------
def s_overview(b):
    t, k = b["tables"], b["kpis"]; s0, s1 = b["period"]
    cnt = lambda n: f"{len(t[n]):,}" if n in t else "n/a"
    return [Paragraph("Company overview & reporting period", H1),
            Paragraph(f"{COMPANY_NAME} is a retail and e-commerce company selling {cnt('products')} products across {cnt('regions')} regions and 4 sales channels, serving {cnt('customers')} registered customers with {cnt('employees')} sales staff. "
                      f"This report covers <b>{s0:%d %b %Y} – {s1:%d %b %Y}</b>.", BODY), Paragraph(DATA_DISCLAIMER, SMALL), Spacer(1, 6)]

def s_exec(b): return [Paragraph("Executive summary", H1)] + bullets(nv.executive_summary(b))

def s_kpis(b):
    k, g = b["kpis"], b["growth"]
    rows = [("Total revenue", money(k["total_revenue"])), ("Total gross profit", money(k["total_profit"])), ("Gross margin", pct(k["profit_margin"])), ("Orders", f"{k['total_orders']:,}"),
            ("Customers", f"{k['total_customers']:,}"), ("Average order value", money(k["avg_order_value"])), ("Units sold", f"{k['units_sold']:,}"), ("Discount rate", pct(k["discount_rate"])),
            (f"Revenue growth MoM ({g.get('latest_month')})", pct(g.get("mom"))), ("Revenue growth YoY", pct(g.get("yoy")))]
    return [Paragraph("Key performance indicators", H1), table(pd.DataFrame(rows, columns=["KPI", "Value"]), widths=[9 * cm, 6 * cm])]

def s_monthly(b):
    m = b["monthly"]; 
    if len(m) < 2: return []
    a, c = m.iloc[-2], m.iloc[-1]; ly = m[m.order_month == f"{int(c.order_month[:4]) - 1}{c.order_month[4:]}"]
    rows = [(n, fmt(c[k]), fmt(a[k]), pct(c[k] / a[k] - 1)) for n, k, fmt in [("Revenue", "revenue", money), ("Gross profit", "profit", money), ("Orders", "orders", lambda v: f"{int(v):,}"), ("Active customers", "customers", lambda v: f"{int(v):,}")]]
    df = pd.DataFrame(rows, columns=["Metric", c.order_month, a.order_month, "Change"])
    out = [Paragraph(f"Monthly performance: {c.order_month}", H1), table(df, widths=[5 * cm, 4 * cm, 4 * cm, 3 * cm])]
    if len(ly): out.append(Paragraph(f"Versus {ly.iloc[0].order_month}: revenue {pct(c.revenue / ly.iloc[0].revenue - 1)}.", BODY))
    return out

def s_sales(b):
    m = b["monthly"]; f = {"revenue": money, "profit": money, "orders": lambda v: f"{int(v):,}"}
    out = [Paragraph("Sales & revenue analysis", H1), img(charts.line(m.order_month, {"Revenue": m.revenue, "Gross profit": m.profit}, "Monthly revenue and gross profit"))]
    for name, key, col in [("By category", "by_category", "category"), ("By region", "by_region", "region_name"), ("By channel", "by_channel", "channel")]:
        out += [Paragraph(name, H2), table(b[key][[col, "revenue", "profit", "orders"]], f, [6 * cm, 3.5 * cm, 3.5 * cm, 2.5 * cm])]
    out += [Paragraph("Quarterly revenue", H2), table(b["quarterly"][["period", "revenue", "profit", "orders"]], f, [4 * cm, 4 * cm, 4 * cm, 3 * cm])]
    return out

def s_financial(b):
    p = b["pnl"]; y = p.assign(year=p.order_month.str[:4]).groupby("year")[["revenue", "cogs", "gross_profit", "marketing", "payroll", "net_profit"]].sum().reset_index()
    y["net margin"] = y.net_profit / y.revenue
    return [Paragraph("Financial performance", H1), img(charts.line(p.order_month, {"Gross profit": p.gross_profit, "Net profit": p.net_profit}, "Gross vs net profit by month")),
            Paragraph("Annual P&L (operating expenses = marketing spend + sales payroll)", H2), table(y, {**{c: money for c in y.columns[1:-1]}, "net margin": pct}),
            Paragraph("Margin by category", H2), table(__import__("analytics.profitability_analysis", fromlist=["x"]).margin_by(b["sales"], "category")[["category", "revenue", "profit", "margin", "discount_rate"]], {"revenue": money, "profit": money, "margin": pct, "discount_rate": pct}),
            Paragraph("Margin by discount depth", H2), table(b["discount_impact"], {"revenue": money, "profit": money, "margin": pct})]

def s_customer(b):
    out = [Paragraph("Customer analytics", H1), Paragraph("Segments", H2), table(b["segments"], {"revenue": money, "profit": money, "aov": money, "revenue_per_customer": money}),
           Paragraph("RFM segmentation", H2), table(b["rfm_summary"], {"avg_recency": lambda v: f"{v:.0f} d", "avg_frequency": lambda v: f"{v:.1f}", "avg_monetary": money, "total_revenue": money})]
    c = b["clv"]; bh = b["behaviour"]
    out += [Spacer(1, 4)] + bullets([f"Estimated annual churn {c.attrs['annual_churn']:.1%} → expected lifetime {c.attrs['lifetime_years']:.1f} years; median predicted CLV {money(c.predicted_clv.median())}.",
                                    f"Repeat-purchase rate {pct(bh['repeat_rate'])}; {bh['avg_orders_per_customer']:.1f} orders per customer; {bh['avg_items_per_order']:.1f} items per order.",
                                    f"Average month-to-month retention {pct(b['retention'].retention_rate.mean())}."])
    return out

def s_product(b):
    pt = b["product_table"]; f = {"units": lambda v: f"{int(v):,}", "revenue": money, "profit": money, "margin": pct}
    cols = ["product_name", "category", "units", "revenue", "profit", "margin"]
    return [Paragraph("Product performance", H1), img(charts.bars(pt.head(10).product_name, pt.head(10).revenue, "Top 10 products by revenue")), Paragraph("Best sellers", H2), table(pt[cols], f, max_rows=10),
            Paragraph("Weakest performers", H2), table(pt.tail(10).iloc[::-1][cols], f), Paragraph("Category comparison", H2), table(b["category_comparison"], {**f, "revenue_share": pct})]

def s_regional(b):
    rt = b["region_table"]; f = {"revenue": money, "profit": money, "margin": pct, "aov": money, "growth": pct, "target": money, "attainment": pct}
    cols = [c for c in ["region_name", "revenue", "profit", "margin", "growth", "target", "attainment"] if c in rt]
    out = [Paragraph("Regional performance", H1), img(charts.bars(rt.region_name, rt.revenue, "Revenue by region")), table(rt[cols], f)]
    u = b["underperforming_regions"]
    out += [Paragraph("Underperforming regions", H2)] + (bullets([f"{r.region_name}: " + (f"attainment {pct(r.attainment)}, " if "attainment" in u else "") + f"6-month growth {pct(r.growth)}" for r in u.itertuples()]) or [Paragraph("None flagged.", BODY)])
    return out

def s_marketing(b):
    if "campaigns" not in b: return []
    cp = b["campaigns"]; f = {"spend": money, "attributed_revenue": money, "roi": pct, "roas": lambda v: f"{v:.1f}×", "cac": money, "conversion_rate": pct}
    cols = ["campaign_name", "channel", "spend", "attributed_revenue", "roas", "roi", "cac"]
    return [Paragraph("Marketing campaign performance", H1), Paragraph(f"Total spend {money(cp.spend.sum())}; attributed revenue {money(cp.attributed_revenue.sum())} (blended ROAS {cp.attributed_revenue.sum()/cp.spend.sum():.1f}×). ROI = (attributed gross profit − spend) ÷ spend.", BODY),
            Paragraph("Channels", H2), table(b["campaign_channels"], {**f, "revenue": money, "profit": money}), Paragraph("Best campaigns", H2), table(cp[cols], f, max_rows=6),
            Paragraph("Worst campaigns", H2), table(cp.tail(6).iloc[::-1][cols], f)]

def s_inventory(b):
    if "inventory" not in b: return []
    i = b["inventory"]; risk = i[i.risk != "Low"]; cols = ["product_name", "stock_on_hand", "reorder_level", "forecast_units", "months_of_cover", "risk"]
    return [Paragraph("Inventory performance", H1), Paragraph(f"Risk distribution: " + ", ".join(f"{k}: {v}" for k, v in i.risk.value_counts().items()) + f". Inventory value at cost {money(i.inventory_value.sum())}.", BODY),
            Paragraph("Products at shortage risk", H2), table(risk[cols], {"forecast_units": lambda v: f"{v:,.0f}", "months_of_cover": lambda v: f"{v:.1f}"}, max_rows=15),
            Paragraph("Slowest turnover", H2), table(b["turnover"][["product_name", "category", "avg_stock", "turnover_annualised"]], {"avg_stock": lambda v: f"{v:,.0f}", "turnover_annualised": lambda v: f"{v:.1f}×"}, max_rows=8)]

def s_predictions(b):
    out = [Paragraph("Predictive analytics", H1)]
    if "forecast" in b:
        f = b["forecast"]; out += [img(charts.forecast_chart(f["history"], f["forecast"])), table(f["forecast"].assign(month=f["forecast"].month.dt.strftime("%Y-%m")), {"forecast": money, "lower": money, "upper": money}),
            Paragraph(f"Selected model: <b>{f['model']}</b> (chosen on {f['holdout_months']}-month hold-out). MAPE {pct(f['best_metrics']['MAPE'])}, MAE {money(f['best_metrics']['MAE'])}. {f['limitation']}", BODY),
            Paragraph("Back-test of candidate models", H2), table(f["backtest"], {"MAE": money, "RMSE": money, "MAPE": pct})]
    if "churn" in b:
        c = b["churn"]; m = c["metrics"][c["selected_model"]]
        out += [Paragraph("Customer churn risk", H2), Paragraph(f"Churn = no purchase within {c['horizon_days']} days. Model <b>{c['selected_model']}</b> on a temporal hold-out: AUC {m['AUC']:.2f}, precision {m['precision']:.2f}, recall {m['recall']:.2f} (baseline churn rate {m['base_rate']:.0%}). {c['limitation']}", BODY),
                table(c["risk"].head(10)[["customer_id", "churn_probability", "recency", "frequency", "monetary"]], {"churn_probability": pct, "monetary": money})]
    if "inventory" in b: out += [Paragraph(f"Inventory: {int((b['inventory'].risk.isin(['High', 'Stocked out'])).sum())} products are forecast to run short within their supplier lead time.", BODY)]
    for e in b["errors"]: out.append(Paragraph(f"Note: {e}", SMALL))
    return out

def s_anomalies(b):
    a = b["anomalies"]
    if a.empty: return [Paragraph("Risks & anomalies", H1), Paragraph("No anomalies detected.", BODY)]
    return [Paragraph("Business risks & anomalies", H1), table(a[["severity", "type", "entity", "period", "explanation"]], max_rows=18, widths=[1.6 * cm, 2.6 * cm, 3.2 * cm, 1.9 * cm, 7.7 * cm])]

def s_root(b): return [Paragraph("Root-cause analysis", H1)] + bullets(nv.root_cause_text(b.get("root_cause")))

def s_recs(b):
    rows = [dict(Priority=r["priority"], Recommendation=r["title"], Action=r["action"], Evidence="; ".join(r["evidence"][:2]), **{"Est. impact": money(r["est_impact"]) if r["est_impact"] else "n/a"}) for r in b["recommendations"]]
    out = [Paragraph("Recommendations", H1), table(pd.DataFrame(rows), widths=[1.5 * cm, 3.8 * cm, 4.4 * cm, 5 * cm, 2.3 * cm], max_rows=12)]
    out += [Paragraph("Impact basis (assumptions)", H2)] + bullets([f"{r['title']}: {r['impact_basis']}" for r in b["recommendations"] if r["est_impact"]][:8])
    return out

SECTIONS = dict(overview=s_overview, exec=s_exec, kpis=s_kpis, monthly=s_monthly, sales=s_sales, financial=s_financial, customer=s_customer, product=s_product, regional=s_regional,
                marketing=s_marketing, inventory=s_inventory, predictions=s_predictions, anomalies=s_anomalies, root=s_root, recs=s_recs)

def build_pdf(path: Path, title: str, sections: list[str], b: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    def footer(c, d):
        c.saveState(); c.setFont("Helvetica", 7); c.setFillColor(colors.grey); c.drawString(2 * cm, 1.2 * cm, f"{COMPANY_NAME} · {title} · SYNTHETIC DATA"); c.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Page {d.page}"); c.restoreState()
    doc = BaseDocTemplate(str(path), pagesize=A4, title=title, author=COMPANY_NAME, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm, bottomMargin=2 * cm)
    doc.addPageTemplates([PageTemplate("p", [Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height)], onPage=footer)])
    s0, s1 = b["period"]
    cover = ParagraphStyle("cv", parent=H1, fontSize=28, textColor=NAVY, alignment=TA_CENTER, leading=34)
    story = [Spacer(1, 6 * cm), Paragraph(COMPANY_NAME, ParagraphStyle("c0", parent=BODY, fontSize=14, alignment=TA_CENTER, textColor=TEAL)), Spacer(1, 12), Paragraph(title, cover), Spacer(1, 16),
             Paragraph(f"Reporting period: {s0:%d %b %Y} – {s1:%d %b %Y}", ParagraphStyle("c1", parent=BODY, fontSize=12, alignment=TA_CENTER)), Spacer(1, 6),
             Paragraph(f"Generated {datetime.now():%d %b %Y %H:%M} by the Autonomous Business Intelligence Agent", ParagraphStyle("c2", parent=SMALL, alignment=TA_CENTER)), Spacer(1, 3 * cm),
             Paragraph(DATA_DISCLAIMER, ParagraphStyle("c3", parent=SMALL, alignment=TA_CENTER)), PageBreak()]
    for i, sec in enumerate(sections):
        flow = SECTIONS[sec](b)
        if flow: story += [CondPageBreak(8 * cm)] + flow + [Spacer(1, 10)]
    story += [Paragraph("Conclusion", H1), Paragraph(nv.conclusion(b), BODY)]
    doc.build(story); return path
