import numpy as np, pandas as pd, pytest
from models import forecasting, churn_prediction, anomaly_detection

def test_forecast_and_backtest(sales):
    r = forecasting.forecast_series(forecasting.monthly_series(sales), 3)
    assert len(r["forecast"]) == 3 and (r["forecast"].lower <= r["forecast"].forecast).all() and (r["forecast"].forecast <= r["forecast"].upper).all()
    assert r["best_metrics"]["MAPE"] < 0.25 and r["best_metrics"]["MAPE"] == min(r["backtest"].MAPE)

def test_forecast_needs_history():
    with pytest.raises(ValueError): forecasting.forecast_series(pd.Series([1, 2, 3], index=pd.date_range("2024-01-01", periods=3, freq="MS")))

def test_churn_model_beats_chance(sales):
    r = churn_prediction.train_and_score(sales); m = r["metrics"][r["selected_model"]]
    assert m["AUC"] > 0.65 and r["risk"].churn_probability.between(0, 1).all() and r["risk"].customer_id.is_unique

def test_anomalies_find_planted_events(sales, tables):
    a = anomaly_detection.detect_all(sales, tables["inventory"], tables["products"])
    west = a[(a.type == "Regional revenue") & (a.entity == "West") & (a.period == "2024-06")]
    assert len(west) == 1 and west.iloc[0].direction == "drop"
    assert (a[a.type == "Daily revenue"].period == "2024-03-15").any()           # flash-sale spike
    assert (a.type == "Inventory").any() and a.explanation.str.len().min() > 20

def test_no_false_alarms_on_quiet_data():
    d = pd.date_range("2024-01-01", periods=200); rng = np.random.default_rng(0)
    s = pd.DataFrame({"order_date": d, "net_revenue": 1000 + rng.normal(0, 30, 200)}); assert anomaly_detection.daily_revenue_anomalies(s).empty
