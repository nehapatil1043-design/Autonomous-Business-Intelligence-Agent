import pandas as pd
from utils.schema import TABLE_SPECS

def test_row_counts(tables):
    assert len(tables["orders"]) >= 1000 and len(tables["order_items"]) >= 1000 and len(tables["sales"]) >= 1000 and len(tables["customers"]) >= 1000
    assert set(tables) == set(TABLE_SPECS)

def test_primary_keys_unique(tables):
    for t, spec in TABLE_SPECS.items(): assert tables[t][spec["pk"]].is_unique, t

def test_foreign_keys(tables):
    chk = [("orders", "customer_id", "customers", "customer_id"), ("orders", "region_id", "regions", "region_id"), ("orders", "employee_id", "employees", "employee_id"),
           ("order_items", "order_id", "orders", "order_id"), ("order_items", "product_id", "products", "product_id"), ("sales", "order_id", "orders", "order_id"),
           ("sales", "product_id", "products", "product_id"), ("transactions", "order_id", "orders", "order_id"), ("inventory", "product_id", "products", "product_id"),
           ("products", "supplier_id", "suppliers", "supplier_id"), ("targets", "region_id", "regions", "region_id")]
    for ct, cc, pt, pc in chk:
        assert tables[ct][cc].dropna().isin(tables[pt][pc]).all(), f"{ct}.{cc} -> {pt}.{pc}"

def test_business_logic(tables):
    s, oi, p = tables["sales"], tables["order_items"], tables["products"]
    assert (s.net_revenue - s.cost - s.profit).abs().max() < 0.02
    assert (oi.line_revenue - oi.line_cost - oi.line_profit).abs().max() < 0.02
    assert (p.unit_cost < p.unit_price).all()
    assert (s.gross_revenue - s.discount_amount - s.net_revenue).abs().max() < 0.02
    o = tables["orders"].merge(tables["customers"][["customer_id", "signup_date"]], on="customer_id")
    assert (pd.to_datetime(o.order_date) >= pd.to_datetime(o.signup_date)).all()
    done = set(tables["orders"].query("status == 'Completed'").order_id)
    assert set(s.order_id) <= done

def test_generator_is_reproducible(tmp_path):
    from data.generate_data import generate
    a = generate(7, 1500, tmp_path / "a"); b = generate(7, 1500, tmp_path / "b")
    pd.testing.assert_frame_equal(a["sales"], b["sales"])

def test_dirty_files_exist():
    from utils.config import RAW_DIR
    for n in ("customers_raw", "orders_raw", "products_raw"): assert (RAW_DIR / f"{n}.csv").exists()
