import pandas as pd, streamlit as st
from agents.agent_workflow import run_workflow
from dashboard.components.common import table

def render(ctx):
    st.title("Data & Agent Workflow"); st.caption("Runs all 10 agents through the LangGraph workflow on the active dataset, with retries, validation and human-approval gates.")
    c1, c2, c3 = st.columns(3)
    persist = c1.checkbox("Persist cleaned data to database (sensitive)"); gen = c2.checkbox("Generate PDF/Excel reports (writes files)"); ok = c3.checkbox("✅ I approve the selected actions")
    if st.button("Run agent workflow", type="primary"):
        with st.spinner("Agents working…"):
            st.session_state["wf"] = run_workflow({"type": "tables", "tables": ctx["tables"]}, persist_cleaned=persist, report_types=["executive_summary"] if gen else [], approvals={"persist_cleaned_data": ok, "generate_reports": ok})
    o = st.session_state.get("wf")
    if not o: return
    {"completed": st.success, "completed_with_warnings": st.warning, "awaiting_approval": st.warning, "failed": st.error}[o["status"]](f"Status: {o['status']}" + (f" – pending approval: {o['pending_approvals']}" if o["pending_approvals"] else ""))
    st.subheader("Execution log"); table(pd.DataFrame(o["logs"]), "agent_log")
    for e in o["errors"]: st.error(e)
    q = o.get("quality_report")
    if q: st.subheader("Data-quality report"); st.json(q["summary"]); table(pd.DataFrame([dict(table=t, rows_in=r["rows_in"], rows_out=r["rows_out"], score_before=r["quality_score_before"], score_after=r["quality_score_after"], issues=str(r["issues"])) for t, r in q["tables"].items()]), "quality_report")
    if o.get("eda"): st.subheader("EDA findings"); [st.markdown(f"- {x}") for x in o["eda"]["summary"]]; st.write("Recommended visualisations:", o["eda"]["recommendations"])
    if o.get("insights"): st.subheader("Business-intelligence insights"); [st.markdown(f"- {x}") for x in o["insights"]]
    if o.get("report_paths"): st.success("Reports: " + ", ".join(o["report_paths"].values()))
