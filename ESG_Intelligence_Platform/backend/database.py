"""SQLite persistence: documents, evidence, workflow runs, logs and approvals."""
import json, sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents(id INTEGER PRIMARY KEY, name TEXT, sha256 TEXT UNIQUE, file_type TEXT,
  size_bytes INTEGER, path TEXT, company TEXT, source_type TEXT, status TEXT, error TEXT, warnings TEXT, uploaded_at TEXT);
CREATE TABLE IF NOT EXISTS chunks(id INTEGER PRIMARY KEY, doc_id INTEGER, location TEXT, text TEXT, year TEXT,
  facility TEXT, category TEXT);
CREATE TABLE IF NOT EXISTS facts(id INTEGER PRIMARY KEY, doc_id INTEGER, metric TEXT, category TEXT, value REAL,
  unit TEXT, raw_value TEXT, raw_unit TEXT, year TEXT, facility TEXT, location TEXT, evidence TEXT,
  confidence REAL, basis TEXT);
CREATE TABLE IF NOT EXISTS web_sources(id INTEGER PRIMARY KEY, url TEXT UNIQUE, title TEXT, provider TEXT,
  status TEXT, retrieved_at TEXT, content TEXT);
CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY, objective TEXT, status TEXT, plan TEXT, state TEXT,
  completed TEXT, failed_agent TEXT, error TEXT, started_at TEXT, finished_at TEXT);
CREATE TABLE IF NOT EXISTS agent_logs(id INTEGER PRIMARY KEY, run_id INTEGER, agent TEXT, status TEXT,
  attempt INTEGER, started_at TEXT, finished_at TEXT, duration_ms REAL, summary TEXT, error TEXT);
CREATE TABLE IF NOT EXISTS llm_calls(id INTEGER PRIMARY KEY, run_id INTEGER, agent TEXT, model TEXT,
  prompt_tokens INTEGER, completion_tokens INTEGER, latency_ms REAL, cost_usd REAL, retries INTEGER,
  error TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS answers(id INTEGER PRIMARY KEY, run_id INTEGER, qid TEXT, question TEXT, answer TEXT,
  metric TEXT, status TEXT, confidence REAL, evidence TEXT, method TEXT, approval TEXT DEFAULT 'pending');
CREATE TABLE IF NOT EXISTS resolutions(conflict_key TEXT PRIMARY KEY, value REAL, reviewer TEXT, reason TEXT,
  created_at TEXT);
CREATE TABLE IF NOT EXISTS approvals(id INTEGER PRIMARY KEY, target TEXT, action TEXT, reviewer TEXT,
  comment TEXT, created_at TEXT);
"""

def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

@contextmanager
def connect():
    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(config.DB_PATH, timeout=30)
    con.row_factory = sqlite3.Row
    try:
        con.executescript(SCHEMA)
        yield con
        con.commit()
    finally:
        con.close()

def query(sql: str, params=()) -> list[dict]:
    with connect() as con:
        return [dict(r) for r in con.execute(sql, params).fetchall()]

def execute(sql: str, params=()) -> int:
    with connect() as con:
        return con.execute(sql, params).lastrowid

def insert(table: str, **values) -> int:
    # table/column names come from our own code, never from user input
    values = {k: json.dumps(v) if isinstance(v, (dict, list)) else v for k, v in values.items()}
    cols = ",".join(values)
    marks = ",".join("?" * len(values))
    return execute(f"INSERT INTO {table}({cols}) VALUES({marks})", tuple(values.values()))
