-- Q1 Headline KPIs
SELECT SUM(net_revenue) AS total_revenue, SUM(profit) AS total_profit,
       ROUND(SUM(profit) * 100.0 / SUM(net_revenue), 2) AS profit_margin_pct,
       COUNT(DISTINCT order_id) AS total_orders, COUNT(DISTINCT customer_id) AS active_customers,
       ROUND(SUM(net_revenue) * 1.0 / COUNT(DISTINCT order_id), 2) AS avg_order_value
FROM sales;

-- Q2 KPIs by year (GROUP BY) with HAVING filter
SELECT year, SUM(net_revenue) AS revenue, SUM(profit) AS profit, COUNT(DISTINCT order_id) AS orders
FROM sales GROUP BY year HAVING SUM(net_revenue) > 0 ORDER BY year;

-- Q3 Order status mix (completed vs returned vs cancelled)
SELECT status, COUNT(*) AS orders, ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS pct FROM orders GROUP BY status;
