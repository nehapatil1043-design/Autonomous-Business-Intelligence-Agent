-- Q1 Monthly sales with running total and 3-month moving average (window functions)
SELECT order_month, revenue,
       SUM(revenue) OVER (ORDER BY order_month) AS running_total,
       ROUND(AVG(revenue) OVER (ORDER BY order_month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS moving_avg_3m
FROM v_monthly_revenue ORDER BY order_month;

-- Q2 Sales by channel and quarter
SELECT year, quarter, channel, SUM(net_revenue) AS revenue FROM sales GROUP BY year, quarter, channel ORDER BY year, quarter, revenue DESC;

-- Q3 Top sales employees (INNER JOIN + ROW_NUMBER)
SELECT * FROM (
  SELECT e.employee_name, r.region_name, SUM(s.net_revenue) AS revenue,
         ROW_NUMBER() OVER (ORDER BY SUM(s.net_revenue) DESC) AS rn
  FROM sales s JOIN employees e ON e.employee_id = s.employee_id JOIN regions r ON r.region_id = e.region_id
  GROUP BY e.employee_name, r.region_name) t WHERE rn <= 10;
