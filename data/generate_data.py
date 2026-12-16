"""Synthetic data generator for the fictional retail / e-commerce company.

Run:  python data/generate_data.py [--seed 42] [--orders 20000]

Outputs 12 clean CSVs into data/, three deliberately dirty files into data/raw/
(for the Data Cleaning Agent) and data/data_dictionary.md.
EVERYTHING GENERATED HERE IS SYNTHETIC.

Embedded business scenarios (so the analytics have something real to find):
  * steady growth + Q4 seasonality
  * 2024-03-15 flash sale spike
  * West region revenue collapse in 2024-06 (≈55% of orders lost)
  * a handful of bulk-quantity outlier orders
  * ~25% of customers silently stop buying (churn) at some point
  * a few products stop being replenished late 2024 (stock-out risk)
"""
from __future__ import annotations
import argparse, json
from pathlib import Path
import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parent
START, END = pd.Timestamp("2023-01-01"), pd.Timestamp("2024-12-31")

CATEGORIES = {  # category: (price_lo, price_hi, popularity, subcategories)
    "Electronics": (60, 1200, 1.0, ["Phones", "Laptops", "Audio", "Accessories"]),
    "Home & Kitchen": (15, 400, 1.3, ["Cookware", "Appliances", "Decor"]),
    "Fashion": (15, 250, 1.5, ["Apparel", "Footwear", "Bags"]),
    "Beauty": (8, 120, 1.1, ["Skincare", "Haircare", "Fragrance"]),
    "Sports": (15, 500, 0.9, ["Fitness", "Outdoor", "Team Sports"]),
    "Office": (5, 300, 0.8, ["Furniture", "Stationery", "Tech"]),
}
REGIONS = ["North", "South", "East", "West", "Central", "Northeast", "Southwest", "International"]
REGION_W = np.array([0.18, 0.14, 0.16, 0.15, 0.12, 0.10, 0.09, 0.06])
WEST_ID = 4
CHANNELS = ["Online", "Retail Store", "Marketplace", "Phone"]
CHANNEL_W = [0.5, 0.25, 0.2, 0.05]
SEGMENTS = ["Consumer", "Corporate", "Small Business"]
FIRST = ["Ava","Liam","Noah","Emma","Olivia","Mia","Lucas","Ethan","Sofia","Zoe","Aria","Leo","Maya","Owen","Ella","Ivan","Nina","Omar","Priya","Chen","Yuki","Sara","Tom","Ana","Raj"]
LAST = ["Smith","Johnson","Brown","Garcia","Miller","Davis","Wilson","Moore","Taylor","Anderson","Thomas","Lee","Patel","Kim","Nguyen","Lopez","Clark","Hall","Young","King"]
SEASON = {1:.85,2:.85,3:.95,4:.95,5:1.0,6:1.0,7:.95,8:.95,9:1.0,10:1.05,11:1.35,12:1.5}


def generate(seed: int = 42, n_orders: int = 20000, out: Path = DATA) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    out = Path(out); (out / "raw").mkdir(parents=True, exist_ok=True)

    regions = pd.DataFrame({"region_id": range(1, 9), "region_name": REGIONS,
        "country": ["USA"]*7 + ["Canada"], "regional_manager": [f"{rng.choice(FIRST)} {rng.choice(LAST)}" for _ in REGIONS],
        "population_millions": [round(x, 1) for x in rng.uniform(4, 40, 8)]})

    suppliers = pd.DataFrame({"supplier_id": range(1, 13),
        "supplier_name": [f"{n} Supply Co." for n in ["Apex","Borealis","Cobalt","Delta","Everest","Fulcrum","Granite","Horizon","Ion","Juniper","Keystone","Lumen"]],
        "country": rng.choice(["USA","China","Germany","Vietnam","Mexico","India"], 12),
        "lead_time_days": rng.integers(5, 40, 12), "reliability_score": np.round(rng.uniform(0.75, 0.99, 12), 2)})

    rows, pid = [], 1
    for cat, (lo, hi, _, subs) in CATEGORIES.items():
        for i in range(10):
            price = round(float(np.exp(rng.uniform(np.log(lo), np.log(hi)))) * 1.3, 2)
            rows.append(dict(product_id=pid, product_name=f"{cat.split()[0]} {subs[i % len(subs)]} {pid:03d}", category=cat,
                subcategory=subs[i % len(subs)], supplier_id=int(rng.integers(1, 13)), unit_price=price,
                unit_cost=round(price * rng.uniform(0.50, 0.78), 2), launch_date=(pd.Timestamp("2021-01-01") + pd.Timedelta(days=int(rng.integers(0, 700)))).date()))
            pid += 1
    products = pd.DataFrame(rows)

    n_cust = 3000
    signup = pd.to_datetime("2022-01-01") + pd.to_timedelta(np.sort(rng.integers(0, 1000, n_cust)), unit="D")
    churn_day = np.where(rng.random(n_cust) < 0.25, (signup + pd.to_timedelta(rng.integers(120, 500, n_cust), unit="D")).values, np.datetime64("2100-01-01"))
    customers = pd.DataFrame({"customer_id": range(1, n_cust + 1),
        "customer_name": [f"{rng.choice(FIRST)} {rng.choice(LAST)}" for _ in range(n_cust)],
        "email": [f"user{i}@example.com" for i in range(1, n_cust + 1)],
        "segment": rng.choice(SEGMENTS, n_cust, p=[0.6, 0.15, 0.25]),
        "region_id": rng.choice(range(1, 9), n_cust, p=REGION_W),
        "signup_date": signup.date, "age": rng.integers(18, 75, n_cust),
        "acquisition_channel": rng.choice(["Organic","Paid Search","Social","Email","Referral"], n_cust, p=[.3,.25,.2,.1,.15])})
    activity = rng.lognormal(0, 0.8, n_cust)

    roles = ["Sales Rep", "Account Manager", "Store Manager"]
    employees = pd.DataFrame({"employee_id": range(1, 25), "employee_name": [f"{rng.choice(FIRST)} {rng.choice(LAST)}" for _ in range(24)],
        "role": [roles[i % 3] for i in range(24)], "region_id": [(i % 8) + 1 for i in range(24)],
        "hire_date": [(pd.Timestamp("2018-01-01") + pd.Timedelta(days=int(d))).date() for d in rng.integers(0, 1800, 24)],
        "annual_salary": [int(rng.integers(28, 48)) * 1000 for _ in range(24)]})

    # --- campaigns (spend/impressions filled in after orders exist) ---
    camp_rows = []
    ch_budget = {"Email": (2, 7), "Social": (4, 16), "Paid Search": (6, 24), "Display": (3, 14), "Influencer": (4, 20)}
    for cid in range(1, 25):
        start = START + pd.Timedelta(days=int((cid - 1) * 30 + rng.integers(0, 10)))
        ch = rng.choice(list(ch_budget)); lo, hi = ch_budget[ch]
        camp_rows.append(dict(campaign_id=cid, campaign_name=f"{ch} Campaign {cid:02d}", channel=ch,
            region_id=None if rng.random() < 0.3 else int(rng.integers(1, 9)), start_date=start.date(),
            end_date=(start + pd.Timedelta(days=int(rng.integers(14, 46)))).date(), budget=int(rng.integers(lo, hi)) * 1000,
            quality=float(rng.uniform(0.1, 0.6))))
    camps = pd.DataFrame(camp_rows)
    camps["start"], camps["end"] = pd.to_datetime(camps.start_date), pd.to_datetime(camps.end_date)

    # --- orders ---
    days = pd.date_range(START, END)
    w = (1 + 0.35 * np.arange(len(days)) / len(days)) * np.array([SEASON[d.month] for d in days]) * np.where(days.dayofweek >= 5, 1.15, 1.0)
    w = np.where(days == pd.Timestamp("2024-03-15"), w * 6, w)            # flash sale
    order_dates = np.sort(rng.choice(days.values, n_orders, p=w / w.sum()))
    cust_signup, cust_churn = customers.signup_date.astype("datetime64[ns]").values, churn_day.astype("datetime64[ns]")
    ords = []
    for d in order_dates:
        mask = (cust_signup <= d) & (cust_churn > d)
        p = activity * mask
        if p.sum() == 0: continue
        c = int(rng.choice(n_cust, p=p / p.sum()))
        reg = int(customers.region_id.iat[c]) if rng.random() < 0.85 else int(rng.choice(range(1, 9), p=REGION_W))
        ords.append((pd.Timestamp(d), c + 1, reg))
    orders = pd.DataFrame(ords, columns=["order_date", "customer_id", "region_id"])
    west_june = (orders.region_id == WEST_ID) & (orders.order_date.dt.strftime("%Y-%m") == "2024-06")
    orders = orders[~(west_june & (rng.random(len(orders)) < 0.55))].reset_index(drop=True)   # West collapse
    orders.insert(0, "order_id", range(1, len(orders) + 1))
    reg_emps = employees.groupby("region_id").employee_id.apply(list).to_dict()
    orders["employee_id"] = [int(rng.choice(reg_emps[r])) for r in orders.region_id]
    orders["channel"] = rng.choice(CHANNELS, len(orders), p=CHANNEL_W)
    orders["status"] = rng.choice(["Completed", "Returned", "Cancelled"], len(orders), p=[0.92, 0.04, 0.04])
    cid_col = []
    for d, r in zip(orders.order_date, orders.region_id):
        act = camps[(camps.start <= d) & (camps.end >= d) & (camps.region_id.isna() | (camps.region_id == r))]
        cid_col.append(int(rng.choice(act.campaign_id.values)) if len(act) and rng.random() < act.quality.mean() + 0.1 else None)
    orders["campaign_id"] = pd.array(cid_col, dtype="Int64")
    bulk = set(rng.choice(orders.order_id[orders.status == "Completed"], 6, replace=False).tolist())

    # --- order items ---
    pop = rng.lognormal(0, 0.6, len(products)) * products.category.map({k: v[2] for k, v in CATEGORIES.items()}).values
    pop = pop / pop.sum()
    items, iid = [], 1
    for oid, camp in zip(orders.order_id, orders.campaign_id):
        n = int(rng.choice([1, 2, 3, 4, 5], p=[0.35, 0.3, 0.18, 0.1, 0.07]))
        for k, pr in enumerate(rng.choice(len(products), n, replace=False, p=pop)):
            q = int(rng.choice([1, 2, 3, 4], p=[0.6, 0.25, 0.1, 0.05]))
            if oid in bulk and k == 0:                      # bulk-quantity outlier order
                q = int(rng.integers(40, 61))
            disc = float(rng.choice([0, 0, 0, 5, 10, 15, 20, 25], p=[.3,.2,.15,.1,.1,.07,.05,.03])) if pd.isna(camp) else float(rng.choice([10, 15, 20, 25, 30], p=[.3,.3,.2,.1,.1]))
            up, uc = products.unit_price.iat[pr], products.unit_cost.iat[pr]
            items.append(dict(order_item_id=iid, order_id=oid, product_id=int(products.product_id.iat[pr]), quantity=q, unit_price=up,
                              discount_pct=disc, line_revenue=round(q * up * (1 - disc / 100), 2), line_cost=round(q * uc, 2)))
            iid += 1
    order_items = pd.DataFrame(items)
    order_items["line_profit"] = (order_items.line_revenue - order_items.line_cost).round(2)

    # --- sales: denormalised fact table (completed orders only) ---
    s = order_items.merge(orders, on="order_id").merge(products[["product_id", "category"]], on="product_id")
    s = s[s.status == "Completed"].copy()
    s["gross_revenue"] = (s.quantity * s.unit_price).round(2)
    sales = pd.DataFrame({"sale_id": range(1, len(s) + 1), "order_item_id": s.order_item_id.values, "order_id": s.order_id.values,
        "order_date": s.order_date.dt.date.values, "order_month": s.order_date.dt.strftime("%Y-%m").values, "year": s.order_date.dt.year.values,
        "quarter": s.order_date.dt.quarter.values, "month_num": s.order_date.dt.month.values, "customer_id": s.customer_id.values,
        "product_id": s.product_id.values, "category": s.category.values, "region_id": s.region_id.values, "employee_id": s.employee_id.values,
        "channel": s.channel.values, "quantity": s.quantity.values, "gross_revenue": s.gross_revenue.values,
        "discount_amount": (s.gross_revenue - s.line_revenue).round(2).values, "net_revenue": s.line_revenue.values,
        "cost": s.line_cost.values, "profit": s.line_profit.values})

    # --- campaigns finalised from actual attributed orders ---
    attr = orders[orders.campaign_id.notna()].groupby("campaign_id").size()
    camps["conversions"] = camps.campaign_id.map(attr).fillna(0).astype(int)
    camps["clicks"] = (camps.conversions / rng.uniform(0.02, 0.06, len(camps))).astype(int)
    camps["impressions"] = (camps.clicks / rng.uniform(0.01, 0.03, len(camps))).astype(int)
    camps["spend"] = (camps.budget * rng.uniform(0.85, 1.0, len(camps))).round(2)
    marketing = camps[["campaign_id","campaign_name","channel","region_id","start_date","end_date","budget","spend","impressions","clicks","conversions"]].copy()
    marketing["region_id"] = marketing.region_id.astype("Int64")

    # --- transactions ---
    tot = order_items.groupby("order_id").line_revenue.sum().round(2)
    tr = []
    for r in orders.itertuples():
        amt, m = float(tot[r.order_id]), str(rng.choice(["Credit Card", "Debit Card", "PayPal", "Bank Transfer"], p=[.45, .25, .2, .1]))
        pay_date = r.order_date.date()
        tr.append((r.order_id, r.customer_id, pay_date, m, amt, "Payment", "Failed" if r.status == "Cancelled" else "Success"))
        if r.status == "Returned":
            tr.append((r.order_id, r.customer_id, (r.order_date + pd.Timedelta(days=int(rng.integers(3, 21)))).date(), m, -amt, "Refund", "Refunded"))
    transactions = pd.DataFrame(tr, columns=["order_id","customer_id","transaction_date","payment_method","amount","transaction_type","status"])
    transactions.insert(0, "transaction_id", range(1, len(transactions) + 1))

    # --- inventory: monthly snapshots simulated from actual unit demand ---
    months = pd.period_range("2023-01", "2024-12", freq="M")
    dem = s.assign(m=s.order_date.dt.to_period("M")).groupby(["product_id", "m"]).quantity.sum().unstack(fill_value=0).reindex(columns=months, fill_value=0)
    starved = set(rng.choice(products.product_id, 6, replace=False).tolist())
    inv = []
    for p in products.itertuples():
        stock, avg = int(rng.integers(150, 400)), max(dem.loc[p.product_id].mean() if p.product_id in dem.index else 10, 5)
        reorder = int(avg * 1.5)
        for m in months:
            sold = int(dem.loc[p.product_id, m]) if p.product_id in dem.index else 0
            recv = int(avg * rng.uniform(2.0, 3.0)) if (stock < reorder and not (p.product_id in starved and m >= pd.Period("2024-10"))) else 0
            stock_end = max(stock + recv - sold, 0)
            inv.append((p.product_id, m.to_timestamp("M").date(), recv, sold, stock_end, reorder, int(stock + recv < sold)))
            stock = stock_end
    inventory = pd.DataFrame(inv, columns=["product_id","snapshot_date","units_received","units_sold","stock_on_hand","reorder_level","stockout_flag"])
    inventory.insert(0, "inventory_id", range(1, len(inventory) + 1))

    # --- targets: ~ actual +/- noise; West June target reflects the pre-collapse expectation ---
    act = sales.groupby(["region_id", "order_month"]).net_revenue.sum().reset_index()
    act["revenue_target"] = (act.net_revenue * rng.uniform(0.93, 1.10, len(act))).round(0)
    wj = (act.region_id == WEST_ID) & (act.order_month == "2024-06")
    act.loc[wj, "revenue_target"] = (act.loc[wj, "net_revenue"] / 0.45).round(0)
    targets = act[["region_id", "order_month", "revenue_target"]].rename(columns={"order_month": "target_month"})
    targets.insert(0, "target_id", range(1, len(targets) + 1))

    orders_out = orders.copy(); orders_out["order_date"] = orders_out.order_date.dt.date
    tables = dict(customers=customers, orders=orders_out[["order_id","customer_id","employee_id","region_id","order_date","channel","status","campaign_id"]],
        order_items=order_items, products=products, sales=sales, employees=employees, marketing_campaigns=marketing,
        inventory=inventory, transactions=transactions, regions=regions, targets=targets, suppliers=suppliers)
    for name, df in tables.items():
        df.to_csv(out / f"{name}.csv", index=False)
    _write_dirty(tables, out / "raw", rng)
    _write_dictionary(tables, out / "data_dictionary.md")
    return tables


def _write_dirty(tables, raw: Path, rng):
    """Inject controlled data-quality problems for the Data Cleaning Agent to find."""
    manifest = {}
    c = tables["customers"].copy()
    dup = c.sample(60, random_state=1); c = pd.concat([c, dup], ignore_index=True)
    c.loc[c.sample(90, random_state=2).index, "email"] = None
    c.loc[c.sample(120, random_state=3).index, "segment"] = rng.choice(["consumer", " CORPORATE ", "small business", "Consumer "], 120)
    c.loc[c.sample(25, random_state=4).index, "age"] = rng.choice([-5, 0, 250, 999], 25)
    c["age"] = c["age"].astype("object"); c.loc[c.sample(10, random_state=5).index, "age"] = "unknown"
    c.to_csv(raw / "customers_raw.csv", index=False)
    manifest["customers_raw"] = {"duplicate_rows": 60, "missing_email": 90, "inconsistent_segment": 120, "invalid_age": 25, "non_numeric_age": 10}

    o = tables["orders"].copy().astype({"order_date": "object"})
    o = pd.concat([o, o.sample(80, random_state=6)], ignore_index=True)
    o.loc[o.sample(50, random_state=7).index, "order_date"] = "not-a-date"
    o.loc[o.sample(70, random_state=8).index, "status"] = rng.choice(["completed", "COMPLETED ", "Done"], 70)
    o.loc[o.sample(40, random_state=9).index, "channel"] = None
    o.loc[o.sample(15, random_state=10).index, "order_date"] = "2031-01-01"
    o.to_csv(raw / "orders_raw.csv", index=False)
    manifest["orders_raw"] = {"duplicate_rows": 80, "invalid_dates": 50, "inconsistent_status": 70, "missing_channel": 40, "future_dates": 15}

    p = tables["products"].copy()
    p.loc[p.sample(4, random_state=11).index, "unit_price"] = -10
    p.loc[p.sample(5, random_state=12).index, "unit_cost"] = None
    p.loc[p.sample(3, random_state=13).index, "unit_cost"] = 9999
    p = pd.concat([p, p.sample(3, random_state=14)], ignore_index=True)
    p.to_csv(raw / "products_raw.csv", index=False)
    manifest["products_raw"] = {"negative_price": 4, "missing_cost": 5, "cost_above_price": 3, "duplicate_rows": 3}
    (raw / "_dirty_manifest.json").write_text(json.dumps(manifest, indent=2))


COLUMN_DOCS = {
 "customers": ("Customer master data.", {"customer_id": "Unique customer key (PK)", "customer_name": "Full name (synthetic)", "email": "Contact e-mail (fake)", "segment": "Consumer / Corporate / Small Business", "region_id": "FK → regions", "signup_date": "Date the customer registered", "age": "Age in years", "acquisition_channel": "How the customer was acquired"}),
 "orders": ("One row per order header.", {"order_id": "Unique order key (PK)", "customer_id": "FK → customers", "employee_id": "FK → employees (handling rep)", "region_id": "FK → regions", "order_date": "Date order was placed", "channel": "Online / Retail Store / Marketplace / Phone", "status": "Completed / Returned / Cancelled", "campaign_id": "FK → marketing_campaigns if attributed (nullable)"}),
 "order_items": ("Order line items.", {"order_item_id": "Unique line key (PK)", "order_id": "FK → orders", "product_id": "FK → products", "quantity": "Units ordered", "unit_price": "List price per unit", "discount_pct": "Discount % applied to the line", "line_revenue": "quantity × unit_price × (1 − discount)", "line_cost": "quantity × unit_cost", "line_profit": "line_revenue − line_cost"}),
 "products": ("Product catalogue.", {"product_id": "Unique product key (PK)", "product_name": "Display name", "category": "Product category", "subcategory": "Product sub-category", "supplier_id": "FK → suppliers", "unit_price": "List price", "unit_cost": "Cost of goods per unit", "launch_date": "Launch date"}),
 "sales": ("Denormalised fact table: one row per order line of COMPLETED orders. Primary source for revenue/profit KPIs.", {"sale_id": "Unique key (PK)", "order_item_id": "FK → order_items", "order_id": "FK → orders", "order_date": "Order date", "order_month": "YYYY-MM text, for fast grouping", "year": "Calendar year", "quarter": "Calendar quarter 1-4", "month_num": "Month number 1-12", "customer_id": "FK → customers", "product_id": "FK → products", "category": "Product category (denormalised)", "region_id": "FK → regions", "employee_id": "FK → employees", "channel": "Sales channel", "quantity": "Units sold", "gross_revenue": "quantity × list price", "discount_amount": "gross_revenue − net_revenue", "net_revenue": "Revenue after discount", "cost": "Cost of goods sold", "profit": "net_revenue − cost (gross profit)"}),
 "employees": ("Sales staff.", {"employee_id": "Unique key (PK)", "employee_name": "Name (synthetic)", "role": "Sales Rep / Account Manager / Store Manager", "region_id": "FK → regions", "hire_date": "Hire date", "annual_salary": "Annual salary, USD"}),
 "marketing_campaigns": ("Marketing campaigns; conversions = orders attributed in orders.campaign_id.", {"campaign_id": "Unique key (PK)", "campaign_name": "Name", "channel": "Marketing channel", "region_id": "FK → regions (NULL = all regions)", "start_date": "Campaign start", "end_date": "Campaign end", "budget": "Planned budget USD", "spend": "Actual spend USD", "impressions": "Ad impressions", "clicks": "Clicks", "conversions": "Attributed orders"}),
 "inventory": ("Monthly month-end stock snapshot per product.", {"inventory_id": "Unique key (PK)", "product_id": "FK → products", "snapshot_date": "Month-end date", "units_received": "Units received in the month", "units_sold": "Units sold in the month", "stock_on_hand": "Units in stock at month end", "reorder_level": "Reorder threshold (units)", "stockout_flag": "1 if demand exceeded available stock"}),
 "transactions": ("Payment ledger. Refunds are negative amounts.", {"transaction_id": "Unique key (PK)", "order_id": "FK → orders", "customer_id": "FK → customers", "transaction_date": "Payment / refund date", "payment_method": "Credit Card / Debit Card / PayPal / Bank Transfer", "amount": "USD; negative for refunds", "transaction_type": "Payment / Refund", "status": "Success / Failed / Refunded"}),
 "regions": ("Sales regions.", {"region_id": "Unique key (PK)", "region_name": "Region name", "country": "Country", "regional_manager": "Manager (synthetic)", "population_millions": "Population in millions"}),
 "targets": ("Monthly revenue targets by region.", {"target_id": "Unique key (PK)", "region_id": "FK → regions", "target_month": "YYYY-MM", "revenue_target": "Revenue target USD"}),
 "suppliers": ("Product suppliers.", {"supplier_id": "Unique key (PK)", "supplier_name": "Name", "country": "Country", "lead_time_days": "Replenishment lead time", "reliability_score": "On-time score 0-1"}),
}

def _write_dictionary(tables, path: Path):
    lines = ["# Data Dictionary", "", "> **All data is synthetic** — generated by `data/generate_data.py` (seeded, reproducible). No real company or person is represented.", ""]
    for name, (desc, cols) in COLUMN_DOCS.items():
        df = tables[name]
        lines += [f"## `{name}.csv`  ({len(df):,} rows)", desc, "", "| Column | Datatype | Business meaning |", "|---|---|---|"]
        lines += [f"| `{c}` | {df[c].dtype} | {cols.get(c, '')} |" for c in df.columns]
        lines.append("")
    lines += ["## Controlled data-quality issues (`data/raw/`)", "`customers_raw.csv`, `orders_raw.csv`, `products_raw.csv` contain injected duplicates, missing values, inconsistent labels, invalid dates and impossible values; see `data/raw/_dirty_manifest.json` for the exact counts."]
    path.write_text("\n".join(lines))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--seed", type=int, default=42); ap.add_argument("--orders", type=int, default=20000)
    a = ap.parse_args(); t = generate(a.seed, a.orders)
    for k, v in t.items(): print(f"{k:22s}{len(v):>8,} rows")
    s = t["sales"]; print(f"\nrevenue ${s.net_revenue.sum():,.0f}  profit ${s.profit.sum():,.0f}  margin {s.profit.sum()/s.net_revenue.sum():.1%}")
