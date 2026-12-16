import pytest
from streamlit.testing.v1 import AppTest
PAGES = ["executive_overview", "sales_analytics", "financial_analytics", "customer_analytics", "product_analytics", "regional_analytics", "marketing_analytics",
         "inventory_analytics", "predictive_analytics", "anomaly_detection", "ai_business_analyst", "reports_center", "data_agents"]

def _app(name):
    import importlib
    from dashboard.components import common
    from utils.data_access import load_tables
    ctx = common.get_context(load_tables("csv"), "sample"); importlib.import_module(f"dashboard.pages.{name}").render(ctx)

@pytest.mark.parametrize("page", PAGES)
def test_page_renders(page):
    at = AppTest.from_function(_app, args=(page,), default_timeout=180).run()
    assert not at.exception, [str(e.value)[:300] for e in at.exception]
    assert len(at.title) == 1

def _chat_app():
    from dashboard.components import common
    from dashboard.pages import ai_business_analyst
    from utils.data_access import load_tables
    ai_business_analyst.render(common.get_context(load_tables("csv"), "sample"))

def test_chat_page_answers_question():
    at = AppTest.from_function(_chat_app, default_timeout=180).run()
    at.chat_input[0].set_value("Which region has the lowest sales?").run()
    assert not at.exception and any("International" in m.value for m in at.markdown)
