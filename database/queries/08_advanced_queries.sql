-- A1 RFM base table with NTILE scoring (CTEs + window functions)
WITH base AS (
  SELECT customer_id, CAST(julianday((SELECT MAX(order_date) FROM sales)) - julianday(MAX(order_date)) AS INTEGER) AS recency,
         COUNT(DISTINCT order_id) AS frequency, SUM(net_revenue) AS monetary FROM sales GROUP BY customer_id),
scored AS (SELECT *, NTILE(5) OVER (ORDER BY recency DESC) AS r, NTILE(5) OVER (ORDER BY frequency) AS f, NTILE(5) OVER (ORDER BY monetary) AS m FROM base)
SELECT r, COUNT(*) AS customers, ROUND(AVG(monetary), 2) AS avg_spend FROM scored GROUP BY r ORDER BY r;

-- A2 Region share of monthly revenue and deviation from region median share (anomaly screen)
WITH rm AS (SELECT order_month, region_id, SUM(net_revenue) AS rev FROM sales GROUP BY order_month, region_id),
     sh AS (SELECT *, rev * 1.0 / SUM(rev) OVER (PARTITION BY order_month) AS share FROM rm)
SELECT order_month, region_id, ROUND(share, 4) AS share, ROUND(AVG(share) OVER (PARTITION BY region_id), 4) AS avg_share
FROM sh WHERE region_id = 4 ORDER BY order_month;

-- A3 Inventory at risk: latest stock below reorder level (correlated subquery)
SELECT p.product_name, i.stock_on_hand, i.reorder_level FROM inventory i JOIN products p ON p.product_id = i.product_id
WHERE i.snapshot_date = (SELECT MAX(snapshot_date) FROM inventory) AND i.stock_on_hand < i.reorder_level ORDER BY i.stock_on_hand;

-- A4 Customer cohort retention: first-order month vs later activity
WITH first AS (SELECT customer_id, MIN(order_month) AS cohort FROM sales GROUP BY customer_id)
SELECT f.cohort, COUNT(DISTINCT f.customer_id) AS cohort_size, COUNT(DISTINCT CASE WHEN s.order_month > f.cohort THEN s.customer_id END) AS returned_later
FROM first f JOIN sales s ON s.customer_id = f.customer_id GROUP BY f.cohort ORDER BY f.cohort;
