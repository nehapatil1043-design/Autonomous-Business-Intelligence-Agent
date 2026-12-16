-- Q1 Revenue by customer segment
SELECT c.segment, COUNT(DISTINCT c.customer_id) AS customers, SUM(s.net_revenue) AS revenue,
       ROUND(SUM(s.net_revenue) * 1.0 / COUNT(DISTINCT c.customer_id), 2) AS revenue_per_customer
FROM customers c LEFT JOIN sales s ON s.customer_id = c.customer_id GROUP BY c.segment;

-- Q2 Customers who never purchased (LEFT JOIN anti-join)
SELECT COUNT(*) AS never_purchased FROM customers c LEFT JOIN sales s ON s.customer_id = c.customer_id WHERE s.sale_id IS NULL;

-- Q3 Top-10 customers by profit with DENSE_RANK inside segment
SELECT * FROM (
  SELECT segment, customer_id, profit, DENSE_RANK() OVER (PARTITION BY segment ORDER BY profit DESC) AS seg_rank FROM v_customer_summary) t
WHERE seg_rank <= 3 ORDER BY segment, seg_rank;

-- Q4 Repeat-purchase rate (subquery)
SELECT ROUND(100.0 * SUM(CASE WHEN orders > 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS repeat_customer_pct
FROM (SELECT customer_id, COUNT(DISTINCT order_id) AS orders FROM sales GROUP BY customer_id) x;

-- Q5 Days between consecutive orders per customer (LAG)
SELECT customer_id, order_date, order_id,
       CAST(julianday(order_date) - julianday(LAG(order_date) OVER (PARTITION BY customer_id ORDER BY order_date)) AS INTEGER) AS days_since_prev
FROM (SELECT DISTINCT customer_id, order_id, order_date FROM sales) d LIMIT 100;
-- NOTE: on PostgreSQL replace julianday() difference with  (order_date - LAG(order_date) OVER (...))
