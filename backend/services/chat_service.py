"""AI Business Analyst chat.  Question → intent → plan → execute (analytics / safe SQL) → validate → interpret → visualise → answer.

Every number in an answer comes from a computed result. With OPENAI_API_KEY the LLM may only *rephrase* the verified facts (and write SQL, which is
validated by utils.sql_guard); without a key the same pipeline runs with deterministic templates."""
from __future__ import annotations
import re
import numpy as np, pandas as pd
from analytics.bundle import compute_bundle
from analytics.narrative import root_cause_text
from analytics import revenue_analysis as ra
from agents.sql_analyst_agent import run_question
from database.connection import get_engine, db_has_data
from utils.llm import chat as llm_chat, llm_available

MONTHS = {m.lower(): i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"], 1)}
INTENTS = [  # (intent, regex) – first match wins
 ("report", r"\b(generate|create|make|build).*report|\breport\b.*(monthly|performance)"),
 ("why_change", r"\bwhy\b.*(revenue|sales).*(decreas|drop|fall|fell|declin|down|lower|increas|rise|grew|up)|\bwhy\b.*(decreas|drop|declin)"),
 ("churn", r"churn|stop (purchasing|buying)|likely to (leave|stop)|at risk customers?|retention risk"),
 ("forecast", r"forecast|predict|expected revenue|next (quarter|month)|projection|future revenue"),
 ("risks", r"risk|anomal|unusual|problem|threat|concern"),
 ("improve", r"improve|recommend|should (management|we)|what (can|should)|opportunit"),
 ("best_campaign", r"campaign|marketing (roi|performance)"),
 ("profit_products", r"(product|item).*(profit)|profit.*(product|item)|most profitable"),
 ("region", r"\bregions?\b"),
 ("total_revenue", r"total revenue|how much (revenue|did we)|overall revenue|total sales|\brevenue\b.*\b(so far|overall)\b|^what is our revenue"),
 ("kpi_overview", r"\bkpis?\b|performance overview|how are we doing|business summary|summary"),
]

def classify(q: str) -> str:
    ql = q.lower().strip()
    for name, pat in INTENTS:
        if re.search(pat, ql): return name
    return "sql_fallback"

def parse_month(q: str, months: list[str]) -> str | None:
    m = re.search(r"(" + "|".join(MONTHS) + r")(?:\s+(\d{4}))?", q.lower())
    if not m: return None
    num, yr = MONTHS[m.group(1)], m.group(2)
    cands = [x for x in months if int(x[5:]) == num and (yr is None or x[:4] == yr)]
    return cands[-1] if cands else None

money = lambda v: f"${v:,.0f}"; pct = lambda v: f"{v:+.1%}"

class BusinessAnalystChat:
    def __init__(self, tables: dict[str, pd.DataFrame], engine=None):
        self.tables, self._b = tables, None
        self.engine = engine if engine is not None else (get_engine() if db_has_data() else None)

    @property
    def bundle(self) -> dict:
        if self._b is None: self._b = compute_bundle(self.tables)
        return self._b

    def ask(self, question: str, allow_reports: bool = True) -> dict:
        steps = []; intent = classify(question); steps.append(f"Intent understood: {intent}")
        try: res = getattr(self, f"_h_{intent}")(question, steps, allow_reports) if intent != "sql_fallback" else self._h_sql_fallback(question, steps)
        except Exception as e:
            return dict(answer=f"I could not complete that analysis ({e}). Try rephrasing or ask for a specific metric, region, product or month.", intent=intent, steps=steps + [f"Error: {e}"], figures={}, sql=None, data=None, chart=None, missing=[], source="error")
        steps.append("Result validated (non-empty, finite)")
        res.setdefault("figures", {}); res.setdefault("sql", None); res.setdefault("data", None); res.setdefault("chart", None); res.setdefault("missing", []); res.setdefault("source", "analytics")
        bad = [k for k, v in res["figures"].items() if isinstance(v, float) and not np.isfinite(v)]
        if bad: res["missing"].append(f"Could not compute: {', '.join(bad)}"); res["figures"] = {k: v for k, v in res["figures"].items() if k not in bad}
        if llm_available() and res["source"] != "none":
            txt = llm_chat("You are a business analyst. Rewrite the draft answer for executives in <=120 words. Use ONLY facts present in the draft or figures; never add numbers.", f"Question: {question}\nDraft: {res['answer']}\nFigures: {res['figures']}")
            if txt: res["answer"] = txt; steps.append("Answer phrased by LLM from verified facts")
        res.update(intent=intent, steps=steps); return res

    # ---- handlers ----
    def _h_total_revenue(self, q, steps, _):
        k = self.bundle["kpis"]; steps.append("Plan: aggregate completed sales (KPI engine)")
        sql = run_question("What is our total revenue?", self.engine) if self.engine is not None else None
        return dict(answer=f"Total revenue is {money(k['total_revenue'])} with {money(k['total_profit'])} gross profit ({k['profit_margin']:.1%} margin) from {k['total_orders']:,} orders. Average order value is {money(k['avg_order_value'])}.",
                    figures=dict(total_revenue=k["total_revenue"], total_profit=k["total_profit"], margin=k["profit_margin"], orders=k["total_orders"], avg_order_value=k["avg_order_value"]),
                    sql=sql["sql"] if sql else None, chart=dict(kind="line", df=self.bundle["monthly"][["order_month", "revenue"]], x="order_month", y="revenue", title="Monthly revenue"))

    def _h_kpi_overview(self, q, steps, _):
        b = self.bundle; g = b["growth"]; k = b["kpis"]; a = self._h_total_revenue(q, steps, _)
        a["answer"] += f" Latest month ({g['latest_month']}) revenue changed {pct(g['mom'])} versus the prior month."; return a

    def _h_profit_products(self, q, steps, _):
        pt = self.bundle["product_table"].sort_values("profit", ascending=False).head(10); steps.append("Plan: rank products by gross profit")
        sql = run_question(q, self.engine) if self.engine is not None else None; t = pt.iloc[0]
        return dict(answer=f"{t.product_name} ({t.category}) generates the most profit at {money(t.profit)} ({t.margin:.1%} margin). The top 10 products contribute {money(pt.profit.sum())}, {pt.profit.sum()/self.bundle['kpis']['total_profit']:.0%} of total profit.",
                    figures={r.product_name: r.profit for r in pt.head(5).itertuples()}, data=pt[["product_name", "category", "units", "revenue", "profit", "margin"]],
                    sql=sql["sql"] if sql else None, chart=dict(kind="bar", df=pt, x="product_name", y="profit", title="Top 10 products by profit"))

    def _h_region(self, q, steps, _):
        rt = self.bundle["region_table"].sort_values("revenue"); low = "low" in q.lower() or "worst" in q.lower() or "weak" in q.lower() or "least" in q.lower(); r = rt.iloc[0] if low else rt.iloc[-1]
        extra = f" It is at {r.attainment:.1%} of its revenue target." if "attainment" in rt and pd.notna(r.get("attainment")) else ""
        sql = run_question("Which region has the lowest sales?" if low else "best region", self.engine) if self.engine is not None else None
        return dict(answer=f"{r.region_name} has the {'lowest' if low else 'highest'} sales at {money(r.revenue)} ({money(r.profit)} profit, 6-month growth {r.growth:+.1%}).{extra}",
                    figures={x.region_name: x.revenue for x in rt.itertuples()}, data=rt[["region_name", "revenue", "profit", "orders", "growth"]], sql=sql["sql"] if sql else None, chart=dict(kind="bar", df=rt, x="region_name", y="revenue", title="Revenue by region"))

    def _h_best_campaign(self, q, steps, _):
        cp = self.bundle.get("campaigns"); 
        if cp is None: return dict(answer="No marketing campaign data is loaded.", missing=["marketing_campaigns table"], source="none")
        t, w = cp.iloc[0], cp.iloc[-1]; sql = run_question("Which campaign performed best?", self.engine) if self.engine is not None else None
        return dict(answer=f"{t.campaign_name} performed best: ROI {t.roi:.0%} (spend {money(t.spend)}, attributed revenue {money(t.attributed_revenue)}, ROAS {t.roas:.1f}×). The weakest was {w.campaign_name} with ROI {w.roi:.0%}. ROI = (attributed gross profit − spend) ÷ spend; attribution uses orders tagged to the campaign.",
                    figures=dict(best_roi=t.roi, best_spend=t.spend, worst_roi=w.roi), data=cp[["campaign_name", "channel", "spend", "attributed_revenue", "roi", "roas"]].head(10), sql=sql["sql"] if sql else None, chart=dict(kind="bar", df=cp.head(10), x="campaign_name", y="roi", title="Campaign ROI (top 10)"))

    def _h_why_change(self, q, steps, _):
        b = self.bundle; m = b["monthly"]; months = list(m.order_month); target = parse_month(q, months)
        if target is None and "this month" in q.lower() or target is None and not any(x in q.lower() for x in MONTHS): target = months[-1]
        if target is None: return dict(answer="I couldn't find that month in the data.", missing=["month not in dataset"], source="none")
        i = months.index(target); steps.append(f"Plan: decompose revenue change {months[i-1] if i else '?'} → {target} by volume/AOV and by region, category, channel")
        if i == 0: return dict(answer=f"{target} is the first month in the data, so there is nothing to compare with.", source="none")
        rc = ra.explain_change(b["sales"], months[i - 1], target)
        if rc["delta"] >= 0:
            worst = m.dropna(subset=["mom_growth"]).sort_values("mom_growth").iloc[0]
            txt = f"Revenue did not decrease in {target}: it changed {pct(rc['pct'])} ({money(rc['delta'])}) versus {months[i-1]}. " + " ".join(root_cause_text(rc)[1:2]) + f" The sharpest decline in the dataset was {worst.order_month} ({pct(worst.mom_growth)}); ask me about that month for a root-cause analysis."
        else:
            txt = " ".join(root_cause_text(rc)) 
            a = b["anomalies"]; hit = a[(a.period == target) & (a.type == "Regional revenue")]
            if len(hit): txt += " Anomaly check: " + hit.iloc[0].explanation
        d = rc["drivers"]["region_name"]
        return dict(answer=txt, figures=dict(revenue_prev=rc["revenue_a"], revenue_now=rc["revenue_b"], change=rc["delta"], volume_effect=rc["volume_effect"], aov_effect=rc["aov_effect"]), data=d, chart=dict(kind="bar", df=d, x="region_name", y="delta", title=f"Revenue change by region, {months[i-1]} → {target}"))

    def _h_churn(self, q, steps, _):
        c = self.bundle.get("churn")
        if not c: return dict(answer="Churn modelling needs ≥ 12 months of order history.", missing=["sufficient history"], source="none")
        r = c["risk"]; hi = r[r.risk_band == "High"]; m = c["metrics"][c["selected_model"]]
        return dict(answer=f"{len(hi):,} active customers are at high risk of not purchasing in the next {c['horizon_days']} days (probability ≥ 70%); {int((r.risk_band=='Medium').sum()):,} more are medium risk. The highest-risk customer ID is {int(r.iloc[0].customer_id)} ({r.iloc[0].churn_probability:.0%}). "
                           f"Model: {c['selected_model']} – on a time-based hold-out AUC {m['AUC']:.2f}, precision {m['precision']:.2f}, recall {m['recall']:.2f}. Treat probabilities as a ranking, not certainty.",
                    figures=dict(high_risk=len(hi), medium_risk=int((r.risk_band == 'Medium').sum()), auc=m["AUC"]), data=r.head(15)[["customer_id", "churn_probability", "recency", "frequency", "monetary"]],
                    chart=dict(kind="hist", df=r, x="churn_probability", y=None, title="Distribution of churn probability"))

    def _h_forecast(self, q, steps, _):
        f = self.bundle.get("forecast")
        if not f: return dict(answer="Forecasting needs at least 8 months of history.", missing=["sufficient history"], source="none")
        fc = f["forecast"]; tot = fc.forecast.sum(); lo, hi = fc.lower.sum(), fc.upper.sum()
        return dict(answer=f"Expected revenue for the next 3 months ({fc.month.iloc[0]:%b %Y}–{fc.month.iloc[-1]:%b %Y}) is about {money(tot)} (≈80% range {money(lo)}–{money(hi)}). Model: {f['model']}, chosen by hold-out back-test with MAPE {f['best_metrics']['MAPE']:.1%}. {f['limitation']}",
                    figures=dict(forecast_3m=tot, lower=lo, upper=hi, mape=f["best_metrics"]["MAPE"]), data=fc.assign(month=fc.month.dt.strftime("%Y-%m")), chart=dict(kind="forecast", df=fc, hist=f["history"], title="Revenue forecast"))

    def _h_risks(self, q, steps, _):
        b = self.bundle; a = b["anomalies"]; hi = a[a.severity == "High"]; lines = [f"{r.type} – {r.entity} ({r.period}): {r.explanation}" for r in hi.head(4).itertuples()]
        inv = b.get("inventory"); n_inv = int(inv.risk.isin(["High", "Stocked out"]).sum()) if inv is not None else 0
        return dict(answer=f"{len(hi)} high-severity anomalies and {n_inv} products at stock-out risk were found. Key items: " + " | ".join(lines), figures=dict(high_severity_anomalies=len(hi), products_at_risk=n_inv), data=a.head(15)[["severity", "type", "entity", "period", "explanation"]])

    def _h_improve(self, q, steps, _):
        recs = self.bundle["recommendations"][:5]
        if not recs: return dict(answer="The data does not support any specific recommendation.", source="none")
        txt = "Top priorities backed by the data: " + " ".join(f"({i}) {r['title']} – {r['evidence'][0]}" + (f" Estimated impact {money(r['est_impact'])} ({r['impact_basis']})." if r["est_impact"] else "") for i, r in enumerate(recs, 1))
        return dict(answer=txt, figures={r["title"]: r["est_impact"] or 0.0 for r in recs}, data=pd.DataFrame([dict(priority=r["priority"], recommendation=r["title"], est_impact=r["est_impact"]) for r in recs]))

    def _h_report(self, q, steps, allow):
        if not allow: return dict(answer="Report generation requires approval – use the Reports page.", source="none")
        from reports.report_generator import generate_report
        p = generate_report("monthly_performance", self.bundle, "pdf"); x = generate_report("monthly_performance", self.bundle, "excel")
        return dict(answer=f"I generated the Monthly Business Performance Report: {p.name} (PDF) and {x.name} (Excel), saved in the outputs folder.", figures={}, files=[str(p), str(x)])

    def _h_sql_fallback(self, q, steps):
        if self.engine is None: return dict(answer="I don't have a matching analysis for that question, and no database is connected for free-form queries. Try asking about revenue, profit, products, regions, campaigns, churn, forecasts, risks or recommendations.", missing=["database connection"], source="none")
        r = run_question(q, self.engine); steps.append(f"SQL source: {r['source']}")
        if r["error"] or r["data"].empty: return dict(answer=f"I couldn't answer that from the data ({r['error'] or 'empty result'}). Configure OPENAI_API_KEY to enable free-form SQL, or ask about revenue, profit, products, regions, campaigns, churn, forecasts or risks.", missing=["matching query"], source="none", sql=r["sql"])
        d = r["data"]; return dict(answer=f"{r['explanation']} Showing {len(d)} row(s).", data=d, sql=r["sql"], source="sql")
