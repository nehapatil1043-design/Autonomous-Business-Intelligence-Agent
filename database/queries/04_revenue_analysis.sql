-- Q1 Month-over-month growth (LAG)
SELECT order_month, revenue, LAG(revenue) OVER (ORDER BY order_month) AS prev_month,
       ROUND((revenue - LAG(revenue) OVER (ORDER BY order_month)) * 100.0 / NULLIF(LAG(revenue) OVER (ORDER BY order_month), 0), 2) AS mom_growth_pct
FROM v_monthly_revenue ORDER BY order_month;

-- Q2 Year-over-year growth (LAG 12) using a CTE
WITH m AS (SELECT order_month, revenue FROM v_monthly_revenue)
SELECT order_month, revenue, LAG(revenue, 12) OVER (ORDER BY order_month) AS same_month_last_year,
       ROUND((revenue - LAG(revenue, 12) OVER (ORDER BY order_month)) * 100.0 / NULLIF(LAG(revenue, 12) OVER (ORDER BY order_month), 0), 2) AS yoy_growth_pct
FROM m ORDER BY order_month;

-- Q3 Next month revenue via LEAD, plus best/worst month ranking
SELECT order_month, revenue, LEAD(revenue) OVER (ORDER BY order_month) AS next_month, RANK() OVER (ORDER BY revenue DESC) AS revenue_rank
FROM v_monthly_revenue ORDER BY order_month;
