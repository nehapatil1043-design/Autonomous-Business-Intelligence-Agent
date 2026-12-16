import streamlit as st
from analytics.bundle import compute_bundle
from reports.report_generator import REPORT_TYPES, export_csvs, generate_report, preview_summary
from utils.config import OUTPUT_DIR

def render(ctx):
    st.title("Reports Center"); b0 = ctx["bundle"]; f = ctx["filters"]
    a, c = st.columns([2, 1])
    rt = a.selectbox("Report type", list(REPORT_TYPES), format_func=lambda k: REPORT_TYPES[k]["title"])
    c.markdown("**Period** (from sidebar)"); c.write(f"{f['start']:%Y-%m-%d} → {f['end']:%Y-%m-%d}")
    cats = st.multiselect("Analytical categories to include (Excel sheets)", __import__("reports.excel_generator", fromlist=["x"]).ALL_SHEETS, default=REPORT_TYPES[rt]["xl"], key=f"cats_{rt}")
    pv = preview_summary(rt, b0); st.subheader("Preview"); st.markdown("**PDF sections:** " + " · ".join(pv["pdf_sections"])); [st.markdown(f"- {h}") for h in pv["headline"]]
    if st.button("Generate reports", type="primary"):
        with st.spinner("Building report from live analytics (incl. forecasts & churn model)…"):
            b = compute_bundle(ctx["tables"], f["start"], f["end"], list(f["regions"]) or None, list(f["categories"]) or None, list(f["channels"]) or None)
            from reports.pdf_generator import build_pdf; from reports.excel_generator import build_excel; from datetime import datetime
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S"); out = OUTPUT_DIR / "dashboard"
            st.session_state["report_files"] = dict(pdf=build_pdf(out / f"{rt}_{stamp}.pdf", REPORT_TYPES[rt]["title"], REPORT_TYPES[rt]["pdf"], b), xlsx=build_excel(out / f"{rt}_{stamp}.xlsx", cats, b), csv=export_csvs(b, out))
    rf = st.session_state.get("report_files")
    if rf:
        st.success("Reports ready."); d1, d2 = st.columns(2)
        d1.download_button("⬇ Download PDF", rf["pdf"].read_bytes(), rf["pdf"].name, "application/pdf"); d2.download_button("⬇ Download Excel", rf["xlsx"].read_bytes(), rf["xlsx"].name, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        with st.expander("Export CSV files"):
            for p in rf["csv"]: st.download_button(f"⬇ {p.name}", p.read_bytes(), p.name, "text/csv", key=f"csv_{p.name}")
