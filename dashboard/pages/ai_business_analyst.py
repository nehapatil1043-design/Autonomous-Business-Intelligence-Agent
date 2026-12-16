import plotly.express as px, plotly.graph_objects as go, streamlit as st
from backend.services.chat_service import BusinessAnalystChat
from dashboard.components.common import plot
from utils.llm import llm_available

EXAMPLES = ["What is our total revenue?", "Which products generate the highest profit?", "Which region has the lowest sales?", "Why did revenue decrease in June 2024?", "Which customers are likely to stop purchasing?",
            "Which marketing campaign performed best?", "What are our major business risks?", "What should management improve?", "What is the expected revenue next quarter?", "Generate a monthly business performance report."]

def draw_chart(c):
    if not c: return
    df = c["df"]
    if c["kind"] == "bar": plot(px.bar(df, x=c["x"], y=c["y"], title=c["title"]))
    elif c["kind"] == "line": plot(px.line(df, x=c["x"], y=c["y"], title=c["title"], markers=True))
    elif c["kind"] == "hist": plot(px.histogram(df, x=c["x"], title=c["title"]))
    elif c["kind"] == "forecast":
        h = c["hist"]; fig = go.Figure(); fig.add_scatter(x=h.month, y=h.actual, name="Actual"); fig.add_scatter(x=df.month, y=df.forecast, name="Forecast", mode="lines+markers"); fig.update_layout(title=c["title"]); plot(fig)

def show(r):
    st.markdown(r["answer"])
    if r.get("missing"): st.info("Missing / unavailable: " + "; ".join(r["missing"]))
    draw_chart(r.get("chart"))
    if r.get("data") is not None and len(r["data"]): st.dataframe(r["data"], width="stretch", hide_index=True)
    if r.get("sql"):
        with st.expander("SQL used (validated, read-only)"): st.code(r["sql"], language="sql")
    with st.expander("How I got this answer"): st.write(" → ".join(r["steps"])); st.write({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r["figures"].items()})
    for f in r.get("files", []): st.success(f"Saved: {f}")

def render(ctx):
    st.title("AI Business Analyst"); st.caption(("LLM mode (answers phrased by the model from verified facts)" if llm_available() else "Local analytical mode – no API key needed. Set OPENAI_API_KEY to enable free-form SQL and richer phrasing.") + " · All numbers come from computed results.")
    key = f"chat_{ctx['key']}"
    if key not in st.session_state: st.session_state[key] = []; st.session_state[key + "_bot"] = BusinessAnalystChat(ctx["tables"])
    bot = st.session_state[key + "_bot"]
    with st.expander("Example questions"):
        for q in EXAMPLES:
            if st.button(q, key=f"ex_{q}"): st.session_state["pending_q"] = q
    for role, content in st.session_state[key]:
        with st.chat_message(role):
            if role == "user": st.markdown(content)
            else: show(content)
    q = st.chat_input("Ask a business question…") or st.session_state.pop("pending_q", None)
    if q:
        st.session_state[key].append(("user", q))
        with st.chat_message("user"): st.markdown(q)
        with st.chat_message("assistant"):
            with st.spinner("Analysing…"): r = bot.ask(q)
            show(r)
        st.session_state[key].append(("assistant", r))
