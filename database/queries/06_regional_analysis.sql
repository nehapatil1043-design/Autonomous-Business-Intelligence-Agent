-- Q1 Region revenue vs target (INNER JOIN on aggregated subquery)
SELECT r.region_name, a.revenue, t.target, ROUND(a.revenue * 100.0 / t.target, 1) AS attainment_pct
FROM regions r
JOIN (SELECT region_id, SUM(net_revenue) AS revenue FROM sales GROUP BY region_id) a ON a.region_id = r.region_id
JOIN (SELECT region_id, SUM(revenue_target) AS target FROM targets GROUP BY region_id) t ON t.region_id = r.region_id
ORDER BY attainment_pct;

-- Q2 Region ranking per month
SELECT order_month, region_name, revenue, RANK() OVER (PARTITION BY order_month ORDER BY revenue DESC) AS month_rank
FROM (SELECT s.order_month, r.region_name, SUM(s.net_revenue) AS revenue FROM sales s JOIN regions r ON r.region_id = s.region_id GROUP BY s.order_month, r.region_name) x
ORDER BY order_month, month_rank;

-- Q3 RIGHT JOIN: every region, even those without employees
SELECT r.region_name, COUNT(e.employee_id) AS employees FROM employees e RIGHT JOIN regions r ON r.region_id = e.region_id GROUP BY r.region_name;
