"""Declarative table specifications shared by the collection agent, cleaning agent and loader."""
LOAD_ORDER = ["regions", "suppliers", "products", "customers", "employees", "marketing_campaigns", "orders",
              "order_items", "sales", "transactions", "inventory", "targets"]

TABLE_SPECS = {
 "regions": dict(pk="region_id", required=["region_id", "region_name"], numeric_cols=["region_id", "population_millions"], date_cols=[], cat_cols=["region_name", "country"]),
 "suppliers": dict(pk="supplier_id", required=["supplier_id", "supplier_name"], numeric_cols=["supplier_id", "lead_time_days", "reliability_score"], date_cols=[], cat_cols=["country"]),
 "products": dict(pk="product_id", required=["product_id", "product_name", "category", "unit_price", "unit_cost"], numeric_cols=["product_id", "supplier_id", "unit_price", "unit_cost"],
                  positive_cols=["unit_price"], nonneg_cols=["unit_cost"], date_cols=["launch_date"], cat_cols=["category", "subcategory"]),
 "customers": dict(pk="customer_id", required=["customer_id", "segment", "signup_date"], numeric_cols=["customer_id", "region_id", "age"], date_cols=["signup_date"],
                   cat_cols=["segment", "acquisition_channel"], ranges={"age": (14, 110)}, allowed={"segment": ["Consumer", "Corporate", "Small Business"]}),
 "employees": dict(pk="employee_id", required=["employee_id"], numeric_cols=["employee_id", "region_id", "annual_salary"], positive_cols=["annual_salary"], date_cols=["hire_date"], cat_cols=["role"]),
 "marketing_campaigns": dict(pk="campaign_id", required=["campaign_id", "start_date", "end_date"], numeric_cols=["campaign_id", "region_id", "budget", "spend", "impressions", "clicks", "conversions"],
                             nonneg_cols=["budget", "spend", "impressions", "clicks", "conversions"], date_cols=["start_date", "end_date"], cat_cols=["channel"]),
 "orders": dict(pk="order_id", required=["order_id", "customer_id", "order_date"], numeric_cols=["order_id", "customer_id", "employee_id", "region_id", "campaign_id"], date_cols=["order_date"],
                cat_cols=["channel", "status"], allowed={"status": ["Completed", "Returned", "Cancelled"]}, no_future=["order_date"]),
 "order_items": dict(pk="order_item_id", required=["order_item_id", "order_id", "product_id", "quantity"], numeric_cols=["order_item_id", "order_id", "product_id", "quantity", "unit_price", "discount_pct", "line_revenue", "line_cost", "line_profit"],
                     positive_cols=["quantity"], ranges={"discount_pct": (0, 100)}, date_cols=[], cat_cols=[]),
 "sales": dict(pk="sale_id", required=["sale_id", "order_date", "net_revenue", "cost", "profit", "customer_id", "product_id", "region_id"],
               numeric_cols=["sale_id", "quantity", "gross_revenue", "discount_amount", "net_revenue", "cost", "profit"], positive_cols=["quantity"], date_cols=["order_date"], cat_cols=["category", "channel"], no_future=["order_date"]),
 "transactions": dict(pk="transaction_id", required=["transaction_id", "order_id", "amount"], numeric_cols=["transaction_id", "order_id", "customer_id", "amount"], date_cols=["transaction_date"], cat_cols=["payment_method", "status", "transaction_type"]),
 "inventory": dict(pk="inventory_id", required=["inventory_id", "product_id", "snapshot_date", "stock_on_hand"], numeric_cols=["inventory_id", "product_id", "units_received", "units_sold", "stock_on_hand", "reorder_level", "stockout_flag"],
                   nonneg_cols=["stock_on_hand"], date_cols=["snapshot_date"], cat_cols=[]),
 "targets": dict(pk="target_id", required=["target_id", "region_id", "target_month", "revenue_target"], numeric_cols=["target_id", "region_id", "revenue_target"], date_cols=[], cat_cols=[]),
}
CORE_TABLES = ["sales"]  # minimum needed to run analytics (or derivable from orders + order_items + products)

# Canonical names accepted for uploaded files (e.g. customers_raw.csv → customers)
def canonical_table(name: str) -> str | None:
    n = name.lower().rsplit(".", 1)[0].strip().replace(" ", "_").replace("-", "_")
    for suf in ("_raw", "_dirty", "_data", "_export"):
        if n.endswith(suf): n = n[: -len(suf)]
    return n if n in TABLE_SPECS else None

# Columns where NULL is meaningful (never imputed)
TABLE_SPECS["orders"]["nullable"] = ["campaign_id"]
TABLE_SPECS["marketing_campaigns"]["nullable"] = ["region_id"]
