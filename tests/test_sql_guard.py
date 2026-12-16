import pytest
from utils.sql_guard import validate_sql, execute_readonly, UnsafeSQLError

BAD = ["DROP TABLE sales", "DELETE FROM sales", "UPDATE sales SET profit = 0", "INSERT INTO sales VALUES (1)", "SELECT 1; DROP TABLE sales", "SELECT * FROM sqlite_master",
       "SELECT * FROM users", "SELECT pg_sleep(10)", "SELECT * FROM sales; SELECT * FROM customers", "CREATE TABLE x (a int)", "ALTER TABLE sales ADD COLUMN z int", "",
       "WITH d AS (DELETE FROM sales RETURNING *) SELECT * FROM d", "SELECT * FROM information_schema.tables", "SELECT * FROM pg_catalog.pg_user", "PRAGMA table_info(sales)", "SELECT load_extension('x')"]
GOOD = ["SELECT COUNT(*) FROM sales", "WITH x AS (SELECT region_id, SUM(net_revenue) r FROM sales GROUP BY 1) SELECT * FROM x ORDER BY r DESC",
        "SELECT p.product_name, SUM(s.profit) FROM sales s JOIN products p ON p.product_id = s.product_id GROUP BY 1",
        "SELECT order_month, LAG(revenue) OVER (ORDER BY order_month) FROM v_monthly_revenue", "SELECT 1 UNION SELECT 2"]

@pytest.mark.parametrize("q", BAD)
def test_blocked(q):
    with pytest.raises(UnsafeSQLError): validate_sql(q, dialect="postgres")

@pytest.mark.parametrize("q", GOOD)
def test_allowed(q): assert validate_sql(q, dialect="postgres")

def test_execution_limits_and_readonly(sqlite_engine):
    df = execute_readonly("SELECT * FROM sales", sqlite_engine, limit=5); assert len(df) == 5
    with pytest.raises(UnsafeSQLError): execute_readonly("DELETE FROM sales", sqlite_engine)
    assert execute_readonly("SELECT COUNT(*) AS n FROM sales", sqlite_engine).n[0] > 1000   # data intact
