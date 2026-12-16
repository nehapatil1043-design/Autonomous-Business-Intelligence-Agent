-- PostgreSQL only. Run once as a superuser, then run schema.sql / views.sql inside the new DB.
CREATE DATABASE bi_agent;
CREATE ROLE bi_readonly LOGIN PASSWORD 'change_me';          -- used by the AI SQL agent (read-only)
GRANT CONNECT ON DATABASE bi_agent TO bi_readonly;
-- after loading data:  \c bi_agent  then
-- GRANT SELECT ON ALL TABLES IN SCHEMA public TO bi_readonly;
