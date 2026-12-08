import pytest
import config
from backend import database as db
from backend.ingestion import save_upload
from agents.document_extraction import run
from document_processing.metric_extractor import find_year, from_text

def test_extracts_values_with_references(sample_documents):
    assert run({}).failed == []
    facts = db.query("SELECT * FROM facts WHERE metric='electricity'")
    assert any(f["value"] == 4_850_000 and f["location"] == "page 1" for f in facts)

def test_year_formats():
    assert find_year("FY 2024-25") == find_year("FY25") == "FY2024-25"

def test_missing_value_is_not_invented():
    assert from_text("Electricity consumption is monitored monthly.", "p", None) == []

@pytest.mark.parametrize("name,data", [("a.exe", b"MZ"), ("a.pdf", b"not a pdf"), ("a.csv", b"")])
def test_unsafe_uploads_rejected(name, data):
    with pytest.raises(ValueError):
        save_upload(name, data)

def test_corrupted_file_is_reported():
    save_upload("bad.pdf", b"%PDF-1.7 broken")
    assert len(run({}).failed) == 1
