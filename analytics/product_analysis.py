import pandas as pd

def product_table(s: pd.DataFrame) -> pd.DataFrame:
    t = s.groupby(["product_id", "product_name", "category"]).agg(units=("quantity", "sum"), revenue=("net_revenue", "sum"), profit=("profit", "sum"),
                                                                 discount=("discount_amount", "sum"), gross=("gross_revenue", "sum")).reset_index()
    t["margin"] = t.profit / t.revenue; t["discount_rate"] = t.discount / t.gross
    return t.sort_values("revenue", ascending=False)

def category_comparison(s):
    t = s.groupby("category").agg(units=("quantity", "sum"), revenue=("net_revenue", "sum"), profit=("profit", "sum")).reset_index()
    t["margin"] = t.profit / t.revenue; t["revenue_share"] = t.revenue / t.revenue.sum(); return t.sort_values("revenue", ascending=False)

def demand_trend(s):
    return s.groupby(["order_month", "category"]).quantity.sum().reset_index(name="units")

def abc_classification(pt: pd.DataFrame) -> pd.DataFrame:
    t = pt.sort_values("revenue", ascending=False).copy(); c = t.revenue.cumsum() / t.revenue.sum()
    t["abc"] = pd.cut(c, [0, .8, .95, 1.0001], labels=["A", "B", "C"]); return t
