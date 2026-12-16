"""LangGraph orchestration of the 10 agents.

Features: shared typed state · conditional routing · per-node retry with result validation · human-approval gates for sensitive actions
(persisting cleaned data, writing reports) · structured execution log · graceful degradation (non-critical agent failures do not stop the run).
Falls back to an equivalent sequential executor if langgraph is not installed."""
from __future__ import annotations
import operator, time
from typing import Annotated, Any, TypedDict
import numpy as np
from agents.data_collection_agent import collect
from agents.data_cleaning_agent import cleaning_agent
from agents.eda_agent import eda_agent
from agents.sql_analyst_agent import sql_agent
from agents.kpi_agent import kpi_agent
from agents.anomaly_agent import anomaly_agent
from agents.business_intelligence_agent import bi_agent
from agents.prediction_agent import prediction_agent
from agents.recommendation_agent import build_recommendations
from agents.report_agent import report_agent
from utils.config import AGENT_MAX_RETRIES
from utils.logger import get_logger
log = get_logger("workflow")

class AgentState(TypedDict, total=False):
    source: dict; filters: dict; auto_approve: bool; approvals: dict; persist_cleaned: bool; report_types: list; report_formats: list; engine: Any
    raw_tables: dict; tables: dict; schema_report: dict; source_valid: bool; quality_report: dict; eda: dict; bundle: dict; kpis: dict; sql_results: dict
    anomalies: Any; business_risks: list; insights: list; root_cause: Any; predictions: dict; recommendations: list; report_paths: dict
    retry_counts: dict; failed_node: str; pending_approvals: list; status: str
    logs: Annotated[list, operator.add]; errors: Annotated[list, operator.add]

CRITICAL = {"collect", "clean", "kpi"}

def recommend_agent(state):
    b = state["bundle"]; from analytics.bundle import stage_recommendations
    b = stage_recommendations(b); return {"bundle": b, "recommendations": b["recommendations"]}

def persist_agent(state):
    from database.load_data import load
    counts = load(tables=state["tables"], reset=True); return {"persist_result": counts}

AGENTS = {"collect": collect, "clean": cleaning_agent, "persist": persist_agent, "eda": eda_agent, "kpi": kpi_agent, "sql": sql_agent, "anomaly": anomaly_agent,
          "bi": bi_agent, "predict": prediction_agent, "recommend": recommend_agent, "report": report_agent}

def validate(name: str, state: dict, upd: dict) -> list[str]:
    if name == "collect" and not upd.get("raw_tables"): return ["no tables read"]
    if name == "kpi" and not (upd["kpis"]["total_revenue"] > 0): return ["revenue is not positive"]
    if name == "recommend" and not isinstance(upd.get("recommendations"), list): return ["recommendations missing"]
    return []

def make_node(name: str):
    fn = AGENTS[name]
    def node(state: AgentState) -> dict:
        t0, retry = time.time(), dict(state.get("retry_counts") or {})
        for attempt in range(AGENT_MAX_RETRIES + 1):
            try:
                retry[name] = attempt; st = {**state, "retry_counts": retry}
                upd = fn(st); probs = validate(name, st, upd)
                if probs: raise ValueError("validation failed: " + "; ".join(probs))
                entry = dict(agent=name, status="ok", attempts=attempt + 1, seconds=round(time.time() - t0, 2)); log.info("agent=%s ok (%.2fs, attempts=%d)", name, entry["seconds"], attempt + 1)
                return {**upd, "retry_counts": retry, "logs": [entry]}
            except Exception as e:
                log.warning("agent=%s attempt %d failed: %s", name, attempt + 1, e)
                if attempt == AGENT_MAX_RETRIES:
                    return {"retry_counts": retry, "errors": [f"{name}: {e}"], "logs": [dict(agent=name, status="failed", attempts=attempt + 1, seconds=round(time.time() - t0, 2), error=str(e))],
                            **({"failed_node": name} if name in CRITICAL else {})}
    return node

def approved(state, action): return bool(state.get("auto_approve") or (state.get("approvals") or {}).get(action))

def gate(action: str):
    def g(state):
        if approved(state, action): return {"logs": [dict(agent=f"gate:{action}", status="approved")]}
        return {"pending_approvals": list(state.get("pending_approvals") or []) + [action], "logs": [dict(agent=f"gate:{action}", status="awaiting_approval")]}
    return g

# transitions: node -> function(state) -> next node
def _fail(state): return bool(state.get("failed_node")) or state.get("source_valid") is False
T = {
 "collect": lambda s: "END" if _fail(s) else "clean",
 "clean": lambda s: "END" if _fail(s) else "gate_persist",
 "gate_persist": lambda s: "persist" if (s.get("persist_cleaned") and approved(s, "persist_cleaned_data")) else "eda",
 "persist": lambda s: "eda",
 "eda": lambda s: "kpi",
 "kpi": lambda s: "END" if _fail(s) else "sql",
 "sql": lambda s: "anomaly", "anomaly": lambda s: "bi", "bi": lambda s: "predict", "predict": lambda s: "recommend", "recommend": lambda s: "gate_report",
 "gate_report": lambda s: "report" if (s.get("report_types") and approved(s, "generate_reports")) else "END",
 "report": lambda s: "END",
}

def _nodes():
    n = {k: make_node(k) for k in AGENTS}
    n["gate_persist"] = gate("persist_cleaned_data") if True else None
    n["gate_report"] = gate("generate_reports")
    return n

def _gate_filter(state):  # gates only matter when the action was requested
    return state

def build_graph():
    from langgraph.graph import StateGraph, END
    g = StateGraph(AgentState); nodes = _nodes()
    for k, v in nodes.items(): g.add_node(k, v)
    g.set_entry_point("collect")
    for k, f in T.items(): g.add_conditional_edges(k, f, {**{x: x for x in nodes}, "END": END})
    return g.compile()

def run_sequential(state: dict) -> dict:
    nodes = _nodes(); cur = "collect"; st = dict(state); st.setdefault("logs", []); st.setdefault("errors", [])
    while cur != "END":
        upd = nodes[cur](st)
        for k, v in upd.items(): st[k] = (st.get(k, []) + v) if k in ("logs", "errors") else v
        cur = T[cur](st)
    return st

def run_workflow(source: dict | None = None, *, filters: dict | None = None, auto_approve: bool = False, approvals: dict | None = None, persist_cleaned: bool = False,
                 report_types: list | None = None, report_formats: list | None = None, use_langgraph: bool = True) -> dict:
    init: dict = dict(source=source or {"type": "csv_dir"}, filters=filters or {}, auto_approve=auto_approve, approvals=approvals or {}, persist_cleaned=persist_cleaned,
                      report_types=report_types or [], report_formats=report_formats or ["pdf", "excel"], logs=[], errors=[], retry_counts={}, pending_approvals=[])
    # only request approval for actions that were actually asked for
    try:
        if not use_langgraph: raise ImportError
        out = build_graph().invoke(init, {"recursion_limit": 60})
    except ImportError:
        out = run_sequential(init)
    pend = [a for a in out.get("pending_approvals", []) if (a == "persist_cleaned_data" and out.get("persist_cleaned")) or (a == "generate_reports" and out.get("report_types"))]
    out["pending_approvals"] = pend
    out["status"] = "failed" if out.get("failed_node") or out.get("source_valid") is False else "awaiting_approval" if pend else "completed_with_warnings" if out["errors"] else "completed"
    return out
