import sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent.parent))
import config

@pytest.fixture(autouse=True)
def temp_database(tmp_path, monkeypatch):
    """Each test gets its own empty database and no LLM."""
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(config, "UPLOAD_DIR", tmp_path / "uploads")
    monkeypatch.setattr(config, "LLM_API_KEY", "")

@pytest.fixture
def sample_documents():
    from backend.ingestion import save_upload
    for path in sorted((config.ROOT / "data" / "sample_documents").glob("Verdant_*")):
        save_upload(path.name, path.read_bytes())
