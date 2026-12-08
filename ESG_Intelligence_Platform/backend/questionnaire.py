"""Load a questionnaire from any column layout."""
import io, json
import pandas as pd
import config

def default_questions() -> list[str]:
    return json.loads((config.ROOT / "config" / "default_questions.json").read_text(encoding="utf-8"))

def parse(name: str, data: bytes) -> list[str]:
    """Find the question column by content, not by header name."""
    if name.lower().endswith(".csv"):
        frames = [pd.read_csv(io.BytesIO(data), header=None, dtype=str)]
    elif name.lower().endswith(".xlsx"):
        frames = list(pd.read_excel(io.BytesIO(data), header=None, dtype=str, sheet_name=None).values())
    else:
        raise ValueError("Questionnaire must be CSV or XLSX")
    questions = []
    starters = ("what", "how", "does", "do ", "is ", "are ", "state", "provide", "report", "describe", "list", "disclose", "has ")
    for frame in frames:
        def score(column):
            values = frame[column].dropna().astype(str)
            return sum(len(v) > 15 and (v.strip().endswith("?") or v.lower().startswith(starters)) for v in values)
        if frame.empty:
            continue
        best = max(frame.columns, key=score)
        if score(best) == 0:
            continue
        for value in frame[best].dropna().astype(str):
            value = value.strip()
            if len(value) > 15 and (value.endswith("?") or value.lower().startswith(starters)):
                questions.append(value)
    if not questions:
        raise ValueError("No questions found in the file")
    return questions[:1000]
