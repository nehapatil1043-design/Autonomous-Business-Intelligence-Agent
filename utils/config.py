"""Central configuration. All secrets come from environment variables / .env (never hard-coded)."""
from __future__ import annotations
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:  # python-dotenv is optional
    pass

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
OUTPUT_DIR = ROOT / "outputs"
SQL_DIR = ROOT / "database"

# SQLite by default (zero setup). Set DATABASE_URL=postgresql+psycopg2://user:pw@host:5432/db for PostgreSQL.
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{ROOT / 'bi_agent.db'}")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
COMPANY_NAME = os.getenv("COMPANY_NAME", "Northwind Retail Co.")
DATA_DISCLAIMER = "All data in this project is SYNTHETIC and generated for demonstration purposes."
MAX_SQL_ROWS = int(os.getenv("MAX_SQL_ROWS", "1000"))
SQL_TIMEOUT_MS = int(os.getenv("SQL_TIMEOUT_MS", "10000"))
AGENT_MAX_RETRIES = int(os.getenv("AGENT_MAX_RETRIES", "2"))
