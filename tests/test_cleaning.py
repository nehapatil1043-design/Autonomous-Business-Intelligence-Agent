import json, pandas as pd, pytest
from agents.data_cleaning_agent import clean_table, validate_cleaned
from agents.data_collection_agent import read_file, can_analyse, profile
from utils.config import RAW_DIR

def test_customers_cleaned():
    df, rep = clean_table(pd.read_csv(RAW_DIR / "customers_raw.csv"), "customers")
    assert len(df) == 3000 and df.customer_id.is_unique
    assert set(df.segment.unique()) <= {"Consumer", "Corporate", "Small Business", "Unknown"}
    assert df.age.between(14, 110).all() and rep["quality_score_after"] > rep["quality_score_before"]

def test_orders_cleaned_keeps_nullable_campaign():
    df, rep = clean_table(pd.read_csv(RAW_DIR / "orders_raw.csv"), "orders")
    assert df.order_id.is_unique and df.order_date.notna().all() and set(df.status) <= {"Completed", "Returned", "Cancelled"}
    assert df.campaign_id.isna().mean() > 0.5          # NULL campaign must not be imputed
    assert rep["issues"]["future_dates"] == 15 and rep["issues"]["invalid_dates"] == 50

def test_products_cleaned():
    df, _ = clean_table(pd.read_csv(RAW_DIR / "products_raw.csv"), "products")
    assert len(df) == 60 and (df.unit_price > 0).all() and (df.unit_cost <= df.unit_price).all()

def test_clean_data_untouched(tables):
    df, rep = clean_table(tables["customers"].copy(), "customers")
    assert len(df) == len(tables["customers"]) and not rep["issues"]

def test_read_file_validation():
    with pytest.raises(ValueError): read_file("x.txt", b"a,b")
    with pytest.raises(ValueError): read_file("unknown_table.csv", b"a,b\n1,2")
    assert "customers" in read_file("customers_raw.csv", b"customer_id,segment,signup_date\n1,Consumer,2023-01-01")

def test_can_analyse(tables):
    assert can_analyse(tables) and not can_analyse({"customers": tables["customers"]})
    assert profile({"products": tables["products"].drop(columns="unit_price")})["products"]["missing_required_columns"] == ["unit_price"]
