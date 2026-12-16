import pandas as pd

def _agg(s, by):
    return s.groupby(by).agg(revenue=("net_revenue", "sum"), profit=("profit", "sum"), orders=("order_id", "nunique"), units=("quantity", "sum")).reset_index()

def monthly_sales(s): return _agg(s, "order_month")
def quarterly_sales(s):
    q = _agg(s, ["year", "quarter"]); q["period"] = q.year.astype(str) + "-Q" + q.quarter.astype(str); return q
def yearly_sales(s): return _agg(s, "year")
def by_dimension(s, dim): return _agg(s, dim).sort_values("revenue", ascending=False)
def top_products(s, n=10, ascending=False, by="revenue"):
    return _agg(s, ["product_id", "product_name", "category"]).sort_values(by, ascending=ascending).head(n)
def employee_performance(s, employees):
    e = _agg(s, "employee_id").merge(employees[["employee_id", "employee_name", "role", "region_id"]], on="employee_id")
    return e.sort_values("revenue", ascending=False)
