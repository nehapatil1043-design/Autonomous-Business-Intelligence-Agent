"""Monthly revenue forecasting with honest back-testing.

Candidates: naive, seasonal-naive (×trend), damped Holt, Holt-Winters (additive). The winner is chosen by
hold-out MAPE on the last `holdout` months, then refit on all data. Prediction intervals use hold-out residual spread.
LIMITATIONS: only ~24 monthly points ⇒ seasonality is estimated from ≤2 cycles; intervals are approximate; external drivers
(promotions, macro) are not modelled.
"""
from __future__ import annotations
import warnings
import numpy as np, pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing

def _metrics(y, yhat) -> dict:
    y, yhat = np.asarray(y, float), np.asarray(yhat, float)
    return dict(MAE=float(np.mean(np.abs(y - yhat))), RMSE=float(np.sqrt(np.mean((y - yhat) ** 2))), MAPE=float(np.mean(np.abs((y - yhat) / y))))

def _fit_predict(name: str, train: pd.Series, h: int) -> np.ndarray:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if name == "naive": return np.repeat(train.iloc[-1], h)
        if name == "seasonal_naive":
            if len(train) < 12: raise ValueError("need 12 months")
            g = train.iloc[-6:].sum() / train.iloc[-18:-12].sum() if len(train) >= 18 else 1.0
            return np.array([train.iloc[-12 + (i % 12)] for i in range(h)]) * g
        if name == "holt_damped": return ExponentialSmoothing(train, trend="add", damped_trend=True, initialization_method="estimated").fit().forecast(h).values
        if name == "holt_winters":
            if len(train) < 20: raise ValueError("need ≥20 months")
            return ExponentialSmoothing(train, trend="add", seasonal="add", seasonal_periods=12, initialization_method="estimated").fit().forecast(h).values
    raise ValueError(name)

def forecast_series(y: pd.Series, horizon: int = 3, holdout: int = 4) -> dict:
    """y: monthly series indexed by month-start Timestamps."""
    y = y.astype(float).asfreq("MS")
    if len(y) < 8: raise ValueError("Need at least 8 months of history to forecast.")
    holdout = min(holdout, max(2, len(y) // 5))
    train, test = y.iloc[:-holdout], y.iloc[-holdout:]
    scores, preds = {}, {}
    for name in ["naive", "seasonal_naive", "holt_damped", "holt_winters"]:
        try:
            p = _fit_predict(name, train, holdout); scores[name] = _metrics(test, p); preds[name] = p
        except Exception: continue
    best = min(scores, key=lambda k: scores[k]["MAPE"])
    resid_sd = float(np.std(test.values - preds[best], ddof=1)) if holdout > 1 else float(y.std() * 0.1)
    fc = _fit_predict(best, y, horizon)
    idx = pd.date_range(y.index[-1] + pd.offsets.MonthBegin(1), periods=horizon, freq="MS")
    width = 1.28 * resid_sd * np.sqrt(np.arange(1, horizon + 1))   # ≈80% interval
    f = pd.DataFrame({"month": idx, "forecast": fc, "lower": np.maximum(fc - width, 0), "upper": fc + width})
    return dict(model=best, forecast=f, history=y.reset_index().set_axis(["month", "actual"], axis=1), backtest=pd.DataFrame(scores).T.reset_index().rename(columns={"index": "model"}),
                holdout_months=holdout, best_metrics=scores[best], limitation="Short history (≈24 months): treat intervals as indicative, not guaranteed.")

def monthly_series(sales: pd.DataFrame, col: str = "net_revenue") -> pd.Series:
    m = sales.groupby(sales.order_date.dt.to_period("M").dt.to_timestamp())[col].sum()
    return m
