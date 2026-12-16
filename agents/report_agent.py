"""Agent 10 – Report Generation. Only consumes verified bundle outputs."""
def report_agent(state: dict) -> dict:
    from reports.report_generator import generate_report
    out = {}
    for rt in state.get("report_types") or ["executive_summary"]:
        for fmt in state.get("report_formats") or ["pdf", "excel"]:
            out[f"{rt}.{fmt}"] = str(generate_report(rt, state["bundle"], fmt))
    return {"report_paths": out}
