"""Agent 9 – Business Recommendation Agent. Every recommendation is derived from computed evidence; impact is only estimated where the data supports it
(and the basis of the estimate is stated). No generic advice is emitted if the evidence does not exist."""
from __future__ import annotations
import numpy as np, pandas as pd

def _rec(title, action, evidence, impact=None, basis="", category="General", confidence="Medium"):
    return dict(title=title, action=action, evidence=evidence, est_impact=impact, impact_basis=basis, category=category, confidence=confidence)

def build_recommendations(b: dict) -> list[dict]:
    recs, k = [], b["kpis"]; tot_profit = max(k["total_profit"], 1)
    # 1. Regions
    anom = b["anomalies"]
    if len(anom):
        for r in anom[(anom.type == "Regional revenue") & (anom.direction == "drop")].itertuples():
            lost = r.expected - r.value
            recs.append(_rec(f"Investigate the {r.entity} revenue shortfall in {r.period}", f"Run a root-cause review for {r.entity} ({r.period}): staffing, stock availability, local competitor activity, campaign coverage.",
                             [r.explanation], lost * k["profit_margin"], f"Lost revenue ${lost:,.0f} × gross margin {k['profit_margin']:.1%} (one-off; recurrence risk if cause persists)", "Regional", "High"))
    up = b["underperforming_regions"]
    for r in up.itertuples():
        if getattr(r, "attainment", np.nan) == r.attainment and r.attainment < 0.97:
            gap = r.target - r.revenue
            recs.append(_rec(f"Close the target gap in {r.region_name}", f"Set a recovery plan for {r.region_name}; review pipeline and channel mix.",
                             [f"Attainment {r.attainment:.1%} of ${r.target:,.0f} target", f"6-month growth {r.growth:+.1%}"], gap * 0.5 * r.margin, f"Recovering 50% of the ${gap:,.0f} revenue gap at {r.margin:.1%} margin", "Regional", "Medium"))
    # 2. Marketing
    if "campaigns" in b:
        cp = b["campaigns"]; neg = cp[cp.roi < 0]
        if len(neg):
            recs.append(_rec(f"Stop or rework {len(neg)} campaigns with negative ROI", "Cut or restructure the campaigns below; reallocate the budget to the highest-ROI channel.",
                             [f"{x.campaign_name}: spend ${x.spend:,.0f}, ROI {x.roi:.0%}" for x in neg.sort_values("roi").head(4).itertuples()],
                             float((neg.spend - neg.attributed_profit).sum()), "Combined loss (spend minus attributed gross profit) on those campaigns; repeat only if similar spend continues", "Marketing", "Medium"))
        ch = b["campaign_channels"]
        if len(ch) > 1 and ch.roi.iloc[0] > 0:
            best, worst = ch.iloc[0], ch.iloc[-1]
            recs.append(_rec(f"Shift marketing budget toward {best.channel}", f"Increase {best.channel} spend gradually while monitoring marginal ROI; reduce {worst.channel}.",
                             [f"{best.channel}: ROI {best.roi:.0%}, ROAS {best.roas:.1f}×", f"{worst.channel}: ROI {worst.roi:.0%}, ROAS {worst.roas:.1f}×"], None, "Marginal returns are unknown; test with a controlled budget shift", "Marketing", "Low"))
    # 3. Inventory
    if "inventory" in b:
        inv = b["inventory"]; risky = inv[inv.risk.isin(["Stocked out", "High"])]
        if len(risky):
            pt = b["product_table"].set_index("product_id"); rpu = (pt.revenue / pt.units)
            gap_units = (risky.forecast_units - risky.stock_on_hand).clip(lower=0)
            at_risk = float((gap_units * risky.product_id.map(rpu).fillna(0) * 1.0).sum())
            recs.append(_rec(f"Replenish {len(risky)} products at shortage risk", "Place purchase orders now for stocked-out and high-risk items; expedite suppliers with the longest lead times.",
                             [f"{x.product_name}: stock {int(x.stock_on_hand)}, forecast demand {int(x.forecast_units)}/month, risk {x.risk}" for x in risky.head(4).itertuples()],
                             at_risk * k["profit_margin"], f"Forecast next-month demand not covered by stock × avg revenue/unit × margin ({k['profit_margin']:.1%}); ${at_risk:,.0f} revenue exposed", "Inventory", "Medium"))
    # 4. Churn
    if "churn" in b:
        r = b["churn"]["risk"]; s = b["sales"]; cutoff = s.order_date.max() - pd.Timedelta(days=365)
        p12 = s[s.order_date > cutoff].groupby("customer_id").profit.sum()
        r = r.assign(profit12=r.customer_id.map(p12).fillna(0)); hi = r[r.risk_band == "High"]
        if len(hi):
            exp = float((hi.churn_probability * hi.profit12).sum())
            recs.append(_rec(f"Launch retention outreach to {len(hi):,} high-churn-risk customers", "Win-back offers, personalised outreach; prioritise by profit contribution.",
                             [f"{len(hi):,} customers with churn probability ≥70% (model: {b['churn']['selected_model']}, AUC {b['churn']['metrics'][b['churn']['selected_model']]['AUC']:.2f})", f"Their trailing-12-month gross profit: ${hi.profit12.sum():,.0f}"],
                             exp, "Σ churn probability × trailing-12m profit of high-risk customers (upper bound; assumes none are saved without action)", "Customer", "Medium"))
    rs = b["rfm_summary"]
    if len(rs):
        ch_ = rs[rs.segment_rfm == "Champions"]
        if len(ch_):
            c = ch_.iloc[0]; share = c.total_revenue / rs.total_revenue.sum()
            recs.append(_rec("Protect and grow the Champions segment", "Create a loyalty / early-access programme for top RFM customers.", [f"Champions: {int(c.customers):,} customers ({c.customers/rs.customers.sum():.0%}) generate {share:.0%} of revenue"], None, "Revenue concentration; impact depends on programme design", "Customer", "Medium"))
    # 5. Discounts
    di = b["discount_impact"]
    if len(di) > 1 and (di.band.astype(str) == ">20%").any():
        deep = di[di.band.astype(str) == ">20%"].iloc[0]; base = k["profit_margin"]
        if deep.margin < base - 0.03:
            recs.append(_rec("Limit discounts above 20%", "Introduce approval thresholds for discounts >20%.", [f"Lines discounted >20%: margin {deep.margin:.1%} vs company {base:.1%}", f"Revenue in this band: ${deep.revenue:,.0f}"],
                             float(deep.revenue * (base - deep.margin)), "Margin uplift if deep-discount revenue earned the company-average margin (optimistic: ignores volume lost)", "Pricing", "Low"))
    # 6. Product portfolio
    from analytics.product_analysis import abc_classification
    ab = abc_classification(b["product_table"]); c = ab[ab.abc.astype(str) == "C"]
    if len(c) >= 3:
        recs.append(_rec(f"Review the long tail of {len(c)} low-contribution products", "Rationalise, bundle or reprice class-C products to free working capital.", [f"Class-C products generate only {c.revenue.sum()/ab.revenue.sum():.1%} of revenue ({len(c)} of {len(ab)} products)"], None, "Not estimated: depends on substitution effects", "Product", "Low"))
    for r in recs: r["priority"] = ("High" if r["est_impact"] and r["est_impact"] / tot_profit >= 0.02 else "Medium" if (r["est_impact"] and r["est_impact"] / tot_profit >= 0.005) or r["confidence"] == "High" else "Low")
    order = {"High": 0, "Medium": 1, "Low": 2}
    return sorted(recs, key=lambda r: (order[r["priority"]], -(r["est_impact"] or 0)))
