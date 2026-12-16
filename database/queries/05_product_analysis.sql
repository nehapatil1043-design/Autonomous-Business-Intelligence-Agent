-- Q1 Top 10 products by profit
SELECT product_name, category, units, revenue, profit, ROUND(margin * 100, 2) AS margin_pct FROM v_product_performance ORDER BY profit DESC LIMIT 10;

-- Q2 Best product within each category (RANK, CTE)
WITH ranked AS (SELECT product_name, category, profit, RANK() OVER (PARTITION BY category ORDER BY profit DESC) AS r FROM v_product_performance)
SELECT category, product_name, profit FROM ranked WHERE r = 1;

-- Q3 Products never sold (LEFT JOIN)
SELECT p.product_id, p.product_name FROM products p LEFT JOIN sales s ON s.product_id = p.product_id WHERE s.sale_id IS NULL;

-- Q4 Discount depth vs margin
SELECT CASE WHEN discount_amount * 1.0 / NULLIF(gross_revenue,0) >= 0.20 THEN '20%+' WHEN discount_amount * 1.0 / NULLIF(gross_revenue,0) >= 0.10 THEN '10-20%' ELSE '<10%' END AS discount_band,
       COUNT(*) AS lines, ROUND(SUM(profit) * 100.0 / SUM(net_revenue), 2) AS margin_pct
FROM sales GROUP BY 1 ORDER BY 1;
