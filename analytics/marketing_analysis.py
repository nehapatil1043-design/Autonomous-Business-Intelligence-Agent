import numpy as np, pandas as pd

def campaign_performance(campaigns: pd.DataFrame, orders: pd.DataFrame, sales: pd.DataFrame) -> pd.DataFrame:
    attr = orders[orders.campaign_id.notna()][["order_id", "campaign_id", "customer_id"]].copy(); attr["campaign_id"] = attr.campaign_id.astype(int)
    first = sales.groupby("customer_id").order_id.min()
    first_attr = attr[attr.order_id.isin(first.values)].groupby("campaign_id").size().rename("new_customers")
    rev = sales.merge(attr[["order_id", "campaign_id"]], on="order_id").groupby("campaign_id").agg(attributed_revenue=("net_revenue", "sum"), attributed_profit=("profit", "sum"))
    t = campaigns.merge(rev, on="campaign_id", how="left").merge(first_attr, on="campaign_id", how="left").fillna({"attributed_revenue": 0, "attributed_profit": 0, "new_customers": 0})
    t["ctr"] = t.clicks / t.impressions.replace(0, np.nan); t["conversion_rate"] = t.conversions / t.clicks.replace(0, np.nan)
    t["cost_per_conversion"] = t.spend / t.conversions.replace(0, np.nan); t["cac"] = t.spend / t.new_customers.replace(0, np.nan)
    t["roas"] = t.attributed_revenue / t.spend; t["roi"] = (t.attributed_profit - t.spend) / t.spend
    return t.sort_values("roi", ascending=False)

def channel_summary(cp: pd.DataFrame) -> pd.DataFrame:
    t = cp.groupby("channel").agg(spend=("spend", "sum"), revenue=("attributed_revenue", "sum"), profit=("attributed_profit", "sum"), conversions=("conversions", "sum"), clicks=("clicks", "sum")).reset_index()
    t["roas"] = t.revenue / t.spend; t["roi"] = (t.profit - t.spend) / t.spend; t["conversion_rate"] = t.conversions / t.clicks
    return t.sort_values("roi", ascending=False)
