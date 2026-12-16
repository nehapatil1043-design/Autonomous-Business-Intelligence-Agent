"""Customer churn model. Churn := no purchase in the next `horizon` days.
Time-aware validation: train on features at (T-2h) → labels in (T-2h, T-h];  test on features at (T-h) → labels in (T-h, T].
Final scoring uses features as of T. A logistic-regression baseline is reported alongside gradient boosting.
LIMITATIONS: purchase behaviour only (no service, price or competitor data); synthetic data ⇒ metrics are indicative of the pipeline, not of real-world accuracy."""
from __future__ import annotations
import numpy as np, pandas as pd
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, precision_score, recall_score, f1_score, average_precision_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

FEATURES = ["recency", "frequency", "monetary", "aov", "tenure", "orders_90", "orders_prev_90", "gap_mean", "trend"]

def _orders(s): return s.groupby(["customer_id", "order_id"]).agg(d=("order_date", "first"), v=("net_revenue", "sum")).reset_index()

def features(o: pd.DataFrame, asof: pd.Timestamp) -> pd.DataFrame:
    h = o[o.d <= asof]
    g = h.groupby("customer_id").agg(last=("d", "max"), first=("d", "min"), frequency=("order_id", "nunique"), monetary=("v", "sum"))
    g["recency"] = (asof - g["last"]).dt.days; g["tenure"] = (asof - g["first"]).dt.days; g["aov"] = g.monetary / g.frequency
    g["orders_90"] = h[h.d > asof - pd.Timedelta(days=90)].groupby("customer_id").size(); g["orders_prev_90"] = h[(h.d <= asof - pd.Timedelta(days=90)) & (h.d > asof - pd.Timedelta(days=180))].groupby("customer_id").size()
    g[["orders_90", "orders_prev_90"]] = g[["orders_90", "orders_prev_90"]].fillna(0)
    g["gap_mean"] = (g.tenure / g.frequency.clip(lower=1)).where(g.frequency > 1, g.tenure.clip(lower=30) + 90)
    g["trend"] = g.orders_90 - g.orders_prev_90
    return g[FEATURES]

def _labelled(o, asof, h):
    X = features(o, asof); nxt = set(o[(o.d > asof) & (o.d <= asof + pd.Timedelta(days=h))].customer_id)
    y = (~X.index.isin(nxt)).astype(int); return X, y

def train_and_score(sales: pd.DataFrame, horizon_days: int = 90, seed: int = 42) -> dict:
    o = _orders(sales); T = o.d.max(); h = horizon_days
    if (T - o.d.min()).days < 4 * h: raise ValueError("Not enough history for churn modelling (need ≥ 4× the horizon).")
    Xtr, ytr = _labelled(o, T - pd.Timedelta(days=2 * h), h); Xte, yte = _labelled(o, T - pd.Timedelta(days=h), h)
    gb = GradientBoostingClassifier(n_estimators=150, max_depth=3, random_state=seed).fit(Xtr, ytr)
    lr = make_pipeline(StandardScaler(), LogisticRegression(max_iter=500)).fit(Xtr, ytr)
    def ev(m):
        p = m.predict_proba(Xte)[:, 1]; yhat = (p >= 0.5).astype(int)
        return dict(AUC=float(roc_auc_score(yte, p)), PR_AUC=float(average_precision_score(yte, p)), precision=float(precision_score(yte, yhat, zero_division=0)),
                    recall=float(recall_score(yte, yhat, zero_division=0)), F1=float(f1_score(yte, yhat, zero_division=0)), base_rate=float(np.mean(yte)))
    metrics = {"gradient_boosting": ev(gb), "logistic_baseline": ev(lr)}
    best = "logistic_baseline" if metrics["logistic_baseline"]["AUC"] > metrics["gradient_boosting"]["AUC"] else "gradient_boosting"   # chosen on temporal hold-out AUC
    Xall, yall = pd.concat([Xtr, Xte]), np.r_[ytr, yte]
    final = (make_pipeline(StandardScaler(), LogisticRegression(max_iter=500)) if best == "logistic_baseline" else GradientBoostingClassifier(n_estimators=150, max_depth=3, random_state=seed)).fit(Xall, yall)
    Xnow = features(o, T); Xnow = Xnow[Xnow.recency <= 365]                      # ignore long-dead customers
    risk = pd.DataFrame({"customer_id": Xnow.index, "churn_probability": final.predict_proba(Xnow)[:, 1]}).join(Xnow.reset_index(drop=True))
    risk["risk_band"] = pd.cut(risk.churn_probability, [-.01, .4, .7, 1.01], labels=["Low", "Medium", "High"])
    raw = np.abs(final[-1].coef_[0]) / np.abs(final[-1].coef_[0]).sum() if best == "logistic_baseline" else final.feature_importances_
    imp = pd.Series(raw, index=FEATURES).sort_values(ascending=False).rename("importance").reset_index().rename(columns={"index": "feature"})
    return dict(selected_model=best, metrics=metrics, risk=risk.sort_values("churn_probability", ascending=False), importance=imp, horizon_days=h, asof=T,
                limitation="Behavioural features only; synthetic data. Use probabilities to rank outreach, not as certainties.")
