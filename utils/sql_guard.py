"""SQL safety layer. LLM-generated (or user-typed) SQL NEVER reaches the database without passing validate_sql().

Defence in depth:
  1. Parse with sqlglot → exactly ONE statement, must be SELECT / UNION / WITH-SELECT.
  2. Walk the AST: reject any DML/DDL/command node anywhere (incl. inside CTEs).
  3. Allow-list of tables/views (CTE names are allowed); reject system schemas and dangerous functions.
  4. Execution wrapper: row LIMIT, read-only transaction / PRAGMA query_only, statement timeout.
  5. In production also connect with a database role that only has SELECT (see database/create_database.sql).
"""
from __future__ import annotations
import pandas as pd
import sqlglot
from sqlglot import exp
from sqlalchemy import text
from utils.config import MAX_SQL_ROWS, SQL_TIMEOUT_MS

ALLOWED_TABLES = {"customers", "orders", "order_items", "products", "sales", "employees", "marketing_campaigns", "inventory",
                  "transactions", "regions", "targets", "suppliers", "v_monthly_revenue", "v_product_performance",
                  "v_region_performance", "v_customer_summary", "v_campaign_performance"}
BAD_NODES = (exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create, exp.Alter, exp.Command, exp.Merge, exp.TruncateTable,
             exp.Set, exp.Use, exp.Copy, exp.Grant, exp.Pragma, exp.Transaction, exp.Commit, exp.Rollback, exp.Into)
BAD_FUNCS = ("pg_", "lo_", "dblink", "load_extension", "sleep", "readfile", "writefile", "current_setting", "set_config", "version", "sqlite_")

class UnsafeSQLError(ValueError):
    pass

def validate_sql(sql: str, allowed_tables: set[str] | None = None, dialect: str = "postgres") -> str:
    allowed = {t.lower() for t in (allowed_tables or ALLOWED_TABLES)}
    if not sql or not sql.strip():
        raise UnsafeSQLError("Empty query.")
    try:
        stmts = [s for s in sqlglot.parse(sql, read=dialect) if s is not None]
    except sqlglot.errors.ParseError as e:
        raise UnsafeSQLError(f"SQL could not be parsed: {str(e)[:150]}") from e
    if len(stmts) != 1:
        raise UnsafeSQLError("Exactly one SQL statement is allowed.")
    tree = stmts[0]
    if not isinstance(tree, (exp.Select, exp.Union, exp.Subquery, exp.Intersect, exp.Except)):
        raise UnsafeSQLError("Only read-only SELECT statements are allowed.")
    for node in tree.walk():
        if isinstance(node, BAD_NODES):
            raise UnsafeSQLError(f"Forbidden operation: {type(node).__name__}.")
        if isinstance(node, (exp.Anonymous, exp.Func)):
            name = (node.name or node.key or "").lower()
            if any(name.startswith(b) or name == b for b in BAD_FUNCS):
                raise UnsafeSQLError(f"Forbidden function: {name}.")
    ctes = {c.alias.lower() for c in tree.find_all(exp.CTE)}
    for t in tree.find_all(exp.Table):
        name = t.name.lower()
        if t.db and t.db.lower() not in ("", "public", "main"):
            raise UnsafeSQLError(f"Schema '{t.db}' is not allowed.")
        if name not in allowed and name not in ctes:
            raise UnsafeSQLError(f"Table '{t.name}' is not in the allow-list.")
    return sql.strip().rstrip(";")

def execute_readonly(sql: str, engine, limit: int | None = None) -> pd.DataFrame:
    """Validate then execute inside a read-only wrapper; returns at most `limit` rows."""
    limit = min(limit or MAX_SQL_ROWS, MAX_SQL_ROWS)
    dialect = "postgres" if engine.dialect.name == "postgresql" else "sqlite"
    clean = validate_sql(sql, dialect="postgres" if dialect == "postgres" else "sqlite")
    wrapped = f"SELECT * FROM ({clean}) AS _q LIMIT {int(limit)}"
    with engine.connect() as conn:
        if dialect == "postgresql" or engine.dialect.name == "postgresql":
            conn.execute(text("SET TRANSACTION READ ONLY"))
            conn.execute(text(f"SET LOCAL statement_timeout = {int(SQL_TIMEOUT_MS)}"))
        else:
            conn.execute(text("PRAGMA query_only = ON"))
        try:
            return pd.read_sql(text(wrapped), conn)
        finally:
            if engine.dialect.name == "sqlite":
                conn.execute(text("PRAGMA query_only = OFF"))
            conn.rollback()
