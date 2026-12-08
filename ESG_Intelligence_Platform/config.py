"""Central settings. Secrets come only from environment variables / .env."""
import logging, os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")
DB_PATH = Path(os.getenv("ESG_DB_PATH", ROOT / "database" / "esg.db"))
UPLOAD_DIR = DB_PATH.parent / "uploads"
MAX_FILE_MB = int(os.getenv("MAX_FILE_MB", "25"))

LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "llama-3.3-70b-versatile")
LLM_PRICE_IN = float(os.getenv("LLM_PRICE_IN_PER_M", "0"))    # USD per million tokens
LLM_PRICE_OUT = float(os.getenv("LLM_PRICE_OUT_PER_M", "0"))
LLM_MAX_CALLS_PER_RUN = int(os.getenv("LLM_MAX_CALLS_PER_RUN", "25"))
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
