"""Report orchestration: 12 report types → PDF / Excel / CSV, all generated from a computed analytics bundle (never from static text)."""
from __future__ import annotations
from datetime import datetime
from pathlib import Path
import pandas as pd
from reports.pdf_generator import build_pdf
from reports.excel_generator import build_excel
from utils.config import OUTPUT_DIR

REPORT_TYPES = {
 "executive_summary": dict(title="Executive Summary Report", pdf=["exec", "overview", "kpis", "monthly", "anomalies", "predictions", "recs"], xl=["Executive Summary", "Revenue Analysis", "Recommendations"]),
 "monthly_performance": dict(title="Monthly Business Performance Report", pdf=["overview", "monthly", "kpis", "root", "regional", "anomalies"], xl=["Executive Summary", "Revenue Analysis", "Regional Analysis"]),
 "sales_revenue": dict(title="Sales and Revenue Report", pdf=["overview", "kpis", "sales", "root"], xl=["Executive Summary", "Sales Analysis", "Revenue Analysis"]),
 "financial": dict(title="Financial Performance Report", pdf=["overview", "kpis", "financial"], xl=["Executive Summary", "Profit Analysis", "Revenue Analysis"]),
 "customer": dict(title="Customer Analytics Report", pdf=["overview", "customer", "predictions"], xl=["Executive Summary", "Customer Analysis", "Predictions"]),
 "product": dict(title="Product Performance Report", pdf=["overview", "product"], xl=["Executive Summary", "Product Analysis"]),
 "regional": dict(title="Regional Performance Report", pdf=["overview", "regional", "root"], xl=["Executive Summary", "Regional Analysis"]),
 "marketing": dict(title="Marketing Campaign Report", pdf=["overview", "marketing"], xl=["Executive Summary", "Marketing Analysis"]),
 "inventory": dict(title="Inventory Performance Report", pdf=["overview", "inventory"], xl=["Executive Summary", "Inventory Analysis"]),
 "predictive": dict(title="Predictive Analytics Report", pdf=["overview", "predictions"], xl=["Executive Summary", "Predictions"]),
 "risk_anomaly": dict(title="Business Risk and Anomaly Report", pdf=["overview", "anomalies", "root", "inventory"], xl=["Executive Summary", "Anomalies", "Inventory Analysis"]),
 "recommendations": dict(title="AI-Generated Business Recommendations Report", pdf=["overview", "exec", "recs"], xl=["Executive Summary", "Recommendations"]),
 "full": dict(title="Complete Business Intelligence Report", pdf=["exec", "overview", "kpis", "sales", "financial", "customer", "product", "regional", "marketing", "inventory", "predictions", "anomalies", "root", "recs"],
              xl=["Executive Summary", "Sales Analysis", "Revenue Analysis", "Profit Analysis", "Customer Analysis", "Product Analysis", "Regional Analysis", "Marketing Analysis", "Inventory Analysis", "Predictions", "Recommendations", "Anomalies"]),
}

def generate_report(report_type: str, bundle: dict, fmt: str = "pdf", out_dir: Path | None = None) -> Path:
    if report_type not in REPORT_TYPES: raise ValueError(f"Unknown report type '{report_type}'. Options: {', '.join(REPORT_TYPES)}")
    spec = REPORT_TYPES[report_type]; out = Path(out_dir or OUTPUT_DIR); stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    if fmt == "pdf": return build_pdf(out / f"{report_type}_{stamp}.pdf", spec["title"], spec["pdf"], bundle)
    if fmt in ("excel", "xlsx"): return build_excel(out / f"{report_type}_{stamp}.xlsx", spec["xl"], bundle)
    raise ValueError("fmt must be 'pdf' or 'excel'")

def preview_summary(report_type: str, bundle: dict) -> dict:
    from analytics.narrative import executive_summary
    spec = REPORT_TYPES[report_type]; return dict(title=spec["title"], pdf_sections=spec["pdf"], excel_sheets=spec["xl"], headline=executive_summary(bundle)[:3])

def export_csvs(bundle: dict, out_dir: Path | None = None) -> list[Path]:
    out = Path(out_dir or OUTPUT_DIR) / "csv_export"; out.mkdir(parents=True, exist_ok=True)
    sets = {"monthly": bundle["monthly"], "regions": bundle["region_table"], "products": bundle["product_table"], "rfm": bundle["rfm"], "anomalies": bundle["anomalies"], "pnl": bundle["pnl"]}
    if "campaigns" in bundle: sets["campaigns"] = bundle["campaigns"]
    if "inventory" in bundle: sets["inventory_risk"] = bundle["inventory"]
    if "forecast" in bundle: sets["forecast"] = bundle["forecast"]["forecast"]
    if "churn" in bundle: sets["churn_risk"] = bundle["churn"]["risk"]
    paths = []
    for n, df in sets.items(): p = out / f"{n}.csv"; df.to_csv(p, index=False); paths.append(p)
    return paths
