import sys
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

@pytest.fixture(scope="session")
def tables():
    from utils.data_access import load_tables
    return load_tables("csv")

@pytest.fixture(scope="session")
def sales(tables):
    from utils.data_access import build_sales
    return build_sales(tables)

@pytest.fixture(scope="session")
def bundle(tables):
    from analytics.bundle import compute_bundle
    return compute_bundle(tables)

@pytest.fixture(scope="session")
def sqlite_engine(tmp_path_factory):
    from database.load_data import load
    url = f"sqlite:///{tmp_path_factory.mktemp('db') / 'test.db'}"
    load(url)
    from database.connection import get_engine
    return get_engine(url)
