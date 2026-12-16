import pandas as pd, pytest
from agents.agent_workflow import run_workflow, run_sequential, AgentState
from reports.report_generator import REPORT_TYPES, generate_report, export_csvs
from backend.services.chat_service import BusinessAnalystChat, classify

def test_workflow_end_to_end():
    o = run_workflow({"type": "csv_dir"})
    assert o["status"] == "completed" and [l["agent"] for l in o["logs"] if l["status"] == "ok"][:2] == ["collect", "clean"]
    assert {"eda", "kpi", "sql", "anomaly", "bi", "predict", "recommend"} <= {l["agent"] for l in o["logs"] if l["status"] == "ok"}
    assert o["kpis"]["total_revenue"] > 0 and o["recommendations"] and o["insights"]

def test_workflow_sequential_fallback_matches():
    a, b = run_workflow(use_langgraph=True), run_workflow(use_langgraph=False)
    assert a["kpis"]["total_revenue"] == pytest.approx(b["kpis"]["total_revenue"]) and a["status"] == b["status"]

def test_workflow_stops_on_bad_input():
    o = run_workflow({"type": "files", "files": {"customers.csv": b"customer_id,segment,signup_date\n1,Consumer,2023-01-01"}})
    assert o["status"] == "failed" and not o.get("kpis")

def test_human_approval_gate(tmp_path):
    o = run_workflow({"type": "csv_dir"}, report_types=["executive_summary"], persist_cleaned=True)
    assert o["status"] == "awaiting_approval" and set(o["pending_approvals"]) == {"persist_cleaned_data", "generate_reports"} and not o.get("report_paths")

def test_retry_and_graceful_degradation(monkeypatch):
    import agents.agent_workflow as wf
    calls = {"n": 0}
    def flaky(state): calls["n"] += 1; raise RuntimeError("boom")
    monkeypatch.setitem(wf.AGENTS, "anomaly", flaky)
    o = run_workflow({"type": "csv_dir"})
    assert calls["n"] == 3 and o["status"] == "completed_with_warnings" and "recommend" in {l["agent"] for l in o["logs"]}   # non-critical failure ⇒ pipeline continues

@pytest.mark.parametrize("rt", list(REPORT_TYPES))
def test_all_report_types(rt, bundle, tmp_path):
    p, x = generate_report(rt, bundle, "pdf", tmp_path), generate_report(rt, bundle, "excel", tmp_path)
    assert p.read_bytes()[:4] == b"%PDF" and p.stat().st_size > 3000 and x.stat().st_size > 5000

def test_excel_content(bundle, tmp_path):
    import openpyxl
    wb = openpyxl.load_workbook(generate_report("full", bundle, "excel", tmp_path))
    assert {"Executive Summary", "Sales Analysis", "Revenue Analysis", "Profit Analysis", "Customer Analysis", "Product Analysis", "Regional Analysis", "Marketing Analysis", "Inventory Analysis", "Predictions", "Recommendations"} <= set(wb.sheetnames)
    ws = wb["Revenue Analysis"]; assert ws["B3"].number_format == '"$"#,##0' and len(ws._charts) == 1
    assert abs(sum(ws.cell(r, 2).value for r in range(3, 27)) - bundle["kpis"]["total_revenue"]) < 1

def test_csv_export(bundle, tmp_path): assert all(p.exists() for p in export_csvs(bundle, tmp_path))

def test_chat_intents_and_grounding(tables):
    assert classify("Which region has the lowest sales?") == "region" and classify("Why did revenue decrease this month?") == "why_change" and classify("what's the meaning of life") == "sql_fallback"
    bot = BusinessAnalystChat(tables); k = bot.bundle["kpis"]
    r = bot.ask("What is our total revenue?"); assert f"{k['total_revenue']:,.0f}" in r["answer"] and r["figures"]["total_revenue"] == pytest.approx(k["total_revenue"])
    r = bot.ask("Why did revenue decrease in June 2024?"); assert "West" in r["answer"]
    r = bot.ask("What is the weather on Mars?"); assert r["source"] == "none" and r["missing"]                       # refuses to invent
    r = bot.ask("Show revenue by channel"); assert r["sql"] and r["source"] == "sql"

def test_api(tmp_path):
    from fastapi.testclient import TestClient
    from backend.main import app
    c = TestClient(app)
    assert c.get("/api/health").status_code == 200
    k = c.get("/api/kpis").json()["kpis"]; assert k["total_revenue"] > 0
    assert c.post("/api/sql/execute", json={"sql": "DROP TABLE sales"}).status_code == 400
    assert c.post("/api/sql/execute", json={"sql": "SELECT COUNT(*) AS n FROM sales"}).json()["rows"][0]["n"] > 1000
    assert c.post("/api/ai/ask", json={"question": "Which marketing campaign performed best?"}).json()["intent"] == "best_campaign"
    assert c.post("/api/reports/pdf", json={"report_type": "nope"}).status_code == 404
    r = c.post("/api/reports/pdf", json={"report_type": "executive_summary"}); assert r.status_code == 200 and r.content[:4] == b"%PDF"
    r = c.post("/api/reports/excel", json={"report_type": "sales_revenue", "filters": {"regions": ["West"]}}); assert r.status_code == 200
    assert c.post("/api/analytics/run", json={"start": "2030-01-01"}).status_code == 422
    assert c.get("/api/kpis", params={"dataset_id": "missing"}).status_code == 404
    up = c.post("/api/datasets/upload", files=[("files", ("junk.txt", b"x"))]); assert up.status_code == 400
    assert c.post("/api/agents/run", json={"report_types": ["executive_summary"]}).json()["pending_approvals"] == ["generate_reports"]
