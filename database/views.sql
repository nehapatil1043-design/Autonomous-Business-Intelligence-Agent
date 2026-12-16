DROP VIEW IF EXISTS v_monthly_revenue;
CREATE VIEW v_monthly_revenue AS
SELECT order_month, SUM(net_revenue) AS revenue, SUM(cost) AS cogs, SUM(profit) AS gross_profit,
       COUNT(DISTINCT order_id) AS orders, COUNT(DISTINCT customer_id) AS active_customers
FROM sales GROUP BY order_month;

DROP VIEW IF EXISTS v_product_performance;
CREATE VIEW v_product_performance AS
SELECT p.product_id, p.product_name, p.category, SUM(s.quantity) AS units, SUM(s.net_revenue) AS revenue, SUM(s.profit) AS profit,
       SUM(s.profit) * 1.0 / NULLIF(SUM(s.net_revenue), 0) AS margin
FROM sales s JOIN products p ON p.product_id = s.product_id GROUP BY p.product_id, p.product_name, p.category;

DROP VIEW IF EXISTS v_region_performance;
CREATE VIEW v_region_performance AS
SELECT r.region_id, r.region_name, SUM(s.net_revenue) AS revenue, SUM(s.profit) AS profit, COUNT(DISTINCT s.order_id) AS orders,
       COUNT(DISTINCT s.customer_id) AS customers
FROM regions r LEFT JOIN sales s ON s.region_id = r.region_id GROUP BY r.region_id, r.region_name;

DROP VIEW IF EXISTS v_customer_summary;
CREATE VIEW v_customer_summary AS
SELECT c.customer_id, c.segment, c.region_id, MIN(s.order_date) AS first_order, MAX(s.order_date) AS last_order,
       COUNT(DISTINCT s.order_id) AS orders, SUM(s.net_revenue) AS revenue, SUM(s.profit) AS profit
FROM customers c LEFT JOIN sales s ON s.customer_id = c.customer_id GROUP BY c.customer_id, c.segment, c.region_id;

DROP VIEW IF EXISTS v_campaign_performance;
CREATE VIEW v_campaign_performance AS
SELECT m.campaign_id, m.campaign_name, m.channel, m.spend, m.conversions,
       COALESCE(SUM(s.net_revenue), 0) AS attributed_revenue, COALESCE(SUM(s.profit), 0) AS attributed_profit,
       (COALESCE(SUM(s.profit), 0) - m.spend) * 1.0 / NULLIF(m.spend, 0) AS roi
FROM marketing_campaigns m
LEFT JOIN orders o ON o.campaign_id = m.campaign_id
LEFT JOIN sales s ON s.order_id = o.order_id
GROUP BY m.campaign_id, m.campaign_name, m.channel, m.spend, m.conversions;
