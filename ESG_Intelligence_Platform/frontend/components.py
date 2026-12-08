"""Small reusable UI helpers."""
import json
import pandas as pd
import streamlit as st
from backend import database as db

ICONS = {"success": "✅", "failed": "❌", "running": "⏳", "completed": "✅", "Verified": "🟢",
         "Partially supported": "🟡", "Conflicting": "🟠", "Unsupported": "🔴", "unverified": "⚪"}

def table(rows: list, columns: list | None = None, empty: str = "Nothing to show yet."):
    if not rows:
        st.info(empty)
        return
    frame = pd.DataFrame(rows)
    st.dataframe(frame[columns] if columns else frame, width="stretch", hide_index=True)

def latest_run() -> dict | None:
    rows = db.query("SELECT * FROM runs ORDER BY id DESC LIMIT 1")
    return rows[0] if rows else None

def run_state() -> dict:
    run = latest_run()
    return json.loads(run["state"]) if run else {}

def run_answers() -> list:
    run = latest_run()
    return db.query("SELECT * FROM answers WHERE run_id=? ORDER BY id", (run["id"],)) if run else []
