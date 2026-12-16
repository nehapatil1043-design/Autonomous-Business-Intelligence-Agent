import numpy as np, pandas as pd
from analytics import revenue_analysis as ra, customer_analysis as ca, regional_analysis as rg, marketing_analysis as ma, inventory_analysis as ia

def test_kpis_reconcile(tables, sales):
    k = ra.kpis(sales)
    assert abs(k["total_revenue"] - tables["order_items"].merge(tables["orders"].query("status=='Completed'"), on="order_id").line_revenue.sum()) < 1
    assert abs(k["total_profit"] - (sales.net_revenue - sales.cost).sum()) < 1
    assert abs(k["profit_margin"] - k["total_profit"] / k["total_revenue"]) < 1e-9 and 0.2 < k["profit_margin"] < 0.5
    assert abs(k["avg_order_value"] - k["total_revenue"] / sales.order_id.nunique()) < 1e-6

def test_monthly_sums_to_total(sales):
    m = ra.monthly(sales); assert abs(m.revenue.sum() - sales.net_revenue.sum()) < 1 and len(m) == 24
    assert np.isclose(m.mom_growth.iloc[5], m.revenue.iloc[5] / m.revenue.iloc[4] - 1)

def test_root_cause_decomposition(sales):
    rc = ra.explain_change(sales, "2024-05", "2024-06")
    assert abs(rc["volume_effect"] + rc["aov_effect"] - rc["delta"]) < 1e-6
    assert rc["drivers"]["region_name"].iloc[0].region_name == "West"          # planted West collapse
    assert abs(rc["drivers"]["category"].delta.sum() - rc["delta"]) < 1e-6

def test_rfm_and_clv(sales):
    r = ca.rfm(sales); assert r[["R", "F", "M"]].isin(range(1, 6)).all().all() and len(r) == sales.customer_id.nunique()
    c = ca.clv(sales); assert (c.predicted_clv >= 0).all() and 1 <= c.attrs["lifetime_years"] <= 5

def test_region_targets_and_underperformers(bundle):
    rt = bundle["region_table"]; assert rt.revenue.sum() == pytest_approx(bundle["kpis"]["total_revenue"]) and "attainment" in rt

def pytest_approx(x): 
    import pytest; return pytest.approx(x, rel=1e-6)

def test_campaign_attribution(tables, bundle):
    cp = bundle["campaigns"]; assert (cp.spend > 0).all() and len(cp) == 24
    attributed = tables["orders"].campaign_id.notna().sum(); assert cp.conversions.sum() == attributed
    assert np.allclose(cp.roi, (cp.attributed_profit - cp.spend) / cp.spend)

def test_inventory_risk(bundle):
    inv = bundle["inventory"]; assert set(inv.risk) <= {"Low", "Medium", "High", "Stocked out"} and (inv.risk == "Stocked out").sum() >= 1
