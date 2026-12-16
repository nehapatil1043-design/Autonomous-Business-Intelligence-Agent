-- Portable schema (PostgreSQL 13+; also runs on SQLite for the zero-setup demo).
DROP TABLE IF EXISTS targets; DROP TABLE IF EXISTS inventory; DROP TABLE IF EXISTS transactions; DROP TABLE IF EXISTS sales;
DROP TABLE IF EXISTS order_items; DROP TABLE IF EXISTS orders; DROP TABLE IF EXISTS marketing_campaigns; DROP TABLE IF EXISTS employees;
DROP TABLE IF EXISTS customers; DROP TABLE IF EXISTS products; DROP TABLE IF EXISTS suppliers; DROP TABLE IF EXISTS regions;

CREATE TABLE regions (
  region_id INTEGER PRIMARY KEY, region_name VARCHAR(50) NOT NULL UNIQUE, country VARCHAR(50),
  regional_manager VARCHAR(100), population_millions NUMERIC(6,1) CHECK (population_millions > 0));

CREATE TABLE suppliers (
  supplier_id INTEGER PRIMARY KEY, supplier_name VARCHAR(100) NOT NULL, country VARCHAR(50),
  lead_time_days INTEGER CHECK (lead_time_days >= 0), reliability_score NUMERIC(3,2) CHECK (reliability_score BETWEEN 0 AND 1));

CREATE TABLE products (
  product_id INTEGER PRIMARY KEY, product_name VARCHAR(150) NOT NULL, category VARCHAR(50) NOT NULL, subcategory VARCHAR(50),
  supplier_id INTEGER REFERENCES suppliers(supplier_id), unit_price NUMERIC(12,2) NOT NULL CHECK (unit_price > 0),
  unit_cost NUMERIC(12,2) NOT NULL CHECK (unit_cost >= 0), launch_date DATE);

CREATE TABLE customers (
  customer_id INTEGER PRIMARY KEY, customer_name VARCHAR(100) NOT NULL, email VARCHAR(150),
  segment VARCHAR(30) CHECK (segment IN ('Consumer','Corporate','Small Business')),
  region_id INTEGER REFERENCES regions(region_id), signup_date DATE NOT NULL, age INTEGER CHECK (age BETWEEN 14 AND 110),
  acquisition_channel VARCHAR(30));

CREATE TABLE employees (
  employee_id INTEGER PRIMARY KEY, employee_name VARCHAR(100) NOT NULL, role VARCHAR(40), region_id INTEGER REFERENCES regions(region_id),
  hire_date DATE, annual_salary NUMERIC(12,2) CHECK (annual_salary > 0));

CREATE TABLE marketing_campaigns (
  campaign_id INTEGER PRIMARY KEY, campaign_name VARCHAR(100) NOT NULL, channel VARCHAR(30), region_id INTEGER REFERENCES regions(region_id),
  start_date DATE NOT NULL, end_date DATE NOT NULL, budget NUMERIC(12,2) CHECK (budget >= 0), spend NUMERIC(12,2) CHECK (spend >= 0),
  impressions BIGINT, clicks BIGINT, conversions BIGINT, CHECK (end_date >= start_date));

CREATE TABLE orders (
  order_id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
  employee_id INTEGER REFERENCES employees(employee_id), region_id INTEGER REFERENCES regions(region_id),
  order_date DATE NOT NULL, channel VARCHAR(30), status VARCHAR(20) CHECK (status IN ('Completed','Returned','Cancelled')),
  campaign_id INTEGER REFERENCES marketing_campaigns(campaign_id));

CREATE TABLE order_items (
  order_item_id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES orders(order_id), product_id INTEGER NOT NULL REFERENCES products(product_id),
  quantity INTEGER NOT NULL CHECK (quantity > 0), unit_price NUMERIC(12,2) NOT NULL, discount_pct NUMERIC(5,2) CHECK (discount_pct BETWEEN 0 AND 100),
  line_revenue NUMERIC(14,2) NOT NULL, line_cost NUMERIC(14,2) NOT NULL, line_profit NUMERIC(14,2) NOT NULL);

CREATE TABLE sales (
  sale_id INTEGER PRIMARY KEY, order_item_id INTEGER REFERENCES order_items(order_item_id), order_id INTEGER REFERENCES orders(order_id),
  order_date DATE NOT NULL, order_month CHAR(7) NOT NULL, year INTEGER NOT NULL, quarter INTEGER NOT NULL, month_num INTEGER NOT NULL,
  customer_id INTEGER REFERENCES customers(customer_id), product_id INTEGER REFERENCES products(product_id), category VARCHAR(50),
  region_id INTEGER REFERENCES regions(region_id), employee_id INTEGER REFERENCES employees(employee_id), channel VARCHAR(30),
  quantity INTEGER NOT NULL, gross_revenue NUMERIC(14,2), discount_amount NUMERIC(14,2), net_revenue NUMERIC(14,2) NOT NULL,
  cost NUMERIC(14,2) NOT NULL, profit NUMERIC(14,2) NOT NULL);

CREATE TABLE transactions (
  transaction_id INTEGER PRIMARY KEY, order_id INTEGER REFERENCES orders(order_id), customer_id INTEGER REFERENCES customers(customer_id),
  transaction_date DATE NOT NULL, payment_method VARCHAR(30), amount NUMERIC(14,2) NOT NULL,
  transaction_type VARCHAR(20) CHECK (transaction_type IN ('Payment','Refund')), status VARCHAR(20));

CREATE TABLE inventory (
  inventory_id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL REFERENCES products(product_id), snapshot_date DATE NOT NULL,
  units_received INTEGER, units_sold INTEGER, stock_on_hand INTEGER CHECK (stock_on_hand >= 0), reorder_level INTEGER, stockout_flag INTEGER);

CREATE TABLE targets (
  target_id INTEGER PRIMARY KEY, region_id INTEGER NOT NULL REFERENCES regions(region_id), target_month CHAR(7) NOT NULL,
  revenue_target NUMERIC(14,2) NOT NULL, UNIQUE (region_id, target_month));

CREATE INDEX idx_sales_date ON sales(order_date);
CREATE INDEX idx_sales_month ON sales(order_month);
CREATE INDEX idx_sales_customer ON sales(customer_id);
CREATE INDEX idx_sales_product ON sales(product_id);
CREATE INDEX idx_sales_region ON sales(region_id);
CREATE INDEX idx_orders_customer ON orders(customer_id);
CREATE INDEX idx_orders_date ON orders(order_date);
CREATE INDEX idx_items_order ON order_items(order_id);
CREATE INDEX idx_inventory_product ON inventory(product_id, snapshot_date);
