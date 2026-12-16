from __future__ import annotations
import tempfile
from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
import pandas as pd
from analytics.bundle import compute_bundle
from agents.agent_workflow import run_workflow
from agents.data_collection_agent import read_file, profile, can_analyse
from agents.data_cleaning_agent import clean_all, validate_cleaned
from backend.schemas.models import AskRequest, Filters, ReportRequest, SQLRequest, WorkflowRequest
from backend.services.chat_service import BusinessAnalystChat
from backend.services.state import clean_json, df_json, get_dataset, register
from database.connection import db_has_data, get_engine
from reports.report_generator import REPORT_TYPES, generate_report, preview_summary
from utils.config import OUTPUT_DIR
from utils.data_access import parse_dates
from utils.sql_guard import UnsafeSQLError, execute_readonly
from utils.logger import get_logger
log = get_logger("api"); router = APIRouter(prefix="/api")

def _ds(did):
    try: return get_dataset(did)
    except KeyError: raise HTTPException(404, f"Unknown dataset_id '{did}'")

def _bundle(did, f: Filters | None = None, ml=True):
    f = f or Filters()
    try: return compute_bundle(_ds(did)["tables"], f.start, f.end, f.regions, f.categories, f.channels, include_ml=ml)
    except ValueError as e: raise HTTPException(422, str(e))

@router.get("/health")
def health(): return {"status": "ok", "database": db_has_data()}

@router.post("/datasets/upload")
async def upload(files: list[UploadFile] = File(...)):
    tables = {}
    for f in files:
        try: tables.update(read_file(f.filename or "upload.csv", await f.read()))
        except ValueError as e: raise HTTPException(400, str(e))
        except Exception as e: raise HTTPException(400, f"Could not read {f.filename}: {e}")
    rep = profile(tables); did = register(tables, ", ".join(f.filename or "" for f in files))
    return {"dataset_id": did, "tables": {t: v["rows"] for t, v in rep.items()}, "analysable": can_analyse(tables)}

@router.get("/datasets/{dataset_id}/validate")
def validate(dataset_id: str):
    t = _ds(dataset_id)["tables"]; return clean_json({"schema": profile(t), "analysable": can_analyse(t)})

@router.post("/datasets/{dataset_id}/clean")
def clean(dataset_id: str):
    ds = _ds(dataset_id); cleaned, rep = clean_all(ds["tables"]); probs = validate_cleaned(cleaned)
    if probs: raise HTTPException(422, "; ".join(probs))
    ds["tables"], ds["cleaned"] = parse_dates(cleaned), True; return clean_json({"report": rep})

@router.post("/analytics/run")
def analytics(dataset_id: str = "default", filters: Filters = Filters()):
    b = _bundle(dataset_id, filters, ml=False); return clean_json({"kpis": b["kpis"], "growth": b["growth"], "monthly": b["monthly"], "regions": b["region_table"], "categories": b["by_category"], "channels": b["by_channel"], "top_products": b["product_table"].head(10)})

@router.get("/kpis")
def kpis(dataset_id: str = "default"): b = _bundle(dataset_id, None, ml=False); return clean_json({"kpis": b["kpis"], "growth": b["growth"]})

@router.get("/anomalies")
def anomalies(dataset_id: str = "default"): b = _bundle(dataset_id, None, ml=False); return clean_json({"anomalies": b["anomalies"]})

@router.get("/predictions")
def predictions(dataset_id: str = "default"):
    b = _bundle(dataset_id); out = {"errors": b["errors"]}
    if "forecast" in b: f = b["forecast"]; out["forecast"] = dict(model=f["model"], metrics=f["best_metrics"], backtest=f["backtest"], values=f["forecast"].assign(month=f["forecast"].month.dt.strftime("%Y-%m")))
    if "churn" in b: c = b["churn"]; out["churn"] = dict(model=c["selected_model"], metrics=c["metrics"], top_risk=c["risk"].head(25))
    if "inventory" in b: out["inventory_risk"] = b["inventory"][b["inventory"].risk != "Low"][["product_name", "stock_on_hand", "forecast_units", "months_of_cover", "risk"]]
    return clean_json(out)

@router.get("/dashboard/data")
def dashboard(dataset_id: str = "default"):
    b = _bundle(dataset_id, None, ml=False); return clean_json({"kpis": b["kpis"], "monthly": b["monthly"], "pnl": b["pnl"], "regions": b["region_table"], "recommendations": b["recommendations"][:5]})

@router.post("/sql/execute")
def run_sql(req: SQLRequest):
    if not db_has_data(): raise HTTPException(503, "No database loaded. Run `python -m database.load_data`.")
    try: return clean_json({"rows": df_json(execute_readonly(req.sql, get_engine(), req.limit))})
    except UnsafeSQLError as e: raise HTTPException(400, f"Query rejected: {e}")
    except Exception as e: raise HTTPException(400, f"Query failed: {str(e)[:200]}")

@router.post("/agents/run")
def agents(req: WorkflowRequest):
    ds = _ds(req.dataset_id); out = run_workflow({"type": "tables", "tables": ds["tables"]}, auto_approve=req.auto_approve, approvals=req.approvals, report_types=req.report_types, report_formats=req.report_formats, persist_cleaned=req.persist_cleaned)
    return clean_json({"status": out["status"], "logs": out["logs"], "errors": out["errors"], "pending_approvals": out["pending_approvals"], "quality_report": out.get("quality_report", {}).get("summary"),
                       "insights": out.get("insights"), "business_risks": out.get("business_risks"), "predictions": out.get("predictions"), "recommendations": out.get("recommendations"), "report_paths": out.get("report_paths")})

@router.post("/ai/ask")
def ask(req: AskRequest):
    r = BusinessAnalystChat(_ds(req.dataset_id)["tables"]).ask(req.question, allow_reports=False)
    return clean_json({k: r.get(k) for k in ("answer", "intent", "steps", "figures", "sql", "missing", "source")} | {"data": r.get("data")})

@router.get("/reports/types")
def report_types(): return {k: v["title"] for k, v in REPORT_TYPES.items()}

@router.post("/reports/preview")
def preview(req: ReportRequest):
    if req.report_type not in REPORT_TYPES: raise HTTPException(404, "Unknown report type")
    return clean_json(preview_summary(req.report_type, _bundle(req.dataset_id, req.filters)))

def _report(req: ReportRequest, fmt: str):
    if req.report_type not in REPORT_TYPES: raise HTTPException(404, f"Unknown report type. Options: {list(REPORT_TYPES)}")
    p = generate_report(req.report_type, _bundle(req.dataset_id, req.filters), fmt, OUTPUT_DIR / "api")
    return FileResponse(p, filename=p.name, media_type="application/pdf" if fmt == "pdf" else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

@router.post("/reports/pdf")
def pdf(req: ReportRequest): return _report(req, "pdf")

@router.post("/reports/excel")
def excel(req: ReportRequest): return _report(req, "excel")
