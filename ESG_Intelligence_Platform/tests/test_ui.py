"""Every dashboard page must render without errors."""
from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest
from frontend.dashboard import PAGES
from agents import orchestrator
from backend.questionnaire import default_questions

APP = str(Path(__file__).parent.parent / "app.py")

@pytest.mark.parametrize("page", list(PAGES))
def test_page_renders_with_data(page, sample_documents):
    orchestrator.start_run({"objective": "ui", "questions": default_questions()})
    app = AppTest.from_file(APP, default_timeout=60).run()
    app.sidebar.radio[0].set_value(page).run()
    assert not app.exception
