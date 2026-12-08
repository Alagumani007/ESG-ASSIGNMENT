"""Shared structure: every processor returns blocks of {location, text} or {location, rows}."""
def text_block(location: str, text: str) -> dict:
    return {"location": location, "text": text, "rows": None}

def table_block(location: str, rows: list) -> dict:
    """rows = [(cell_reference, [cell values])]"""
    text = "\n".join(" | ".join("" if v is None else str(v) for v in values) for _, values in rows)
    return {"location": location, "text": text, "rows": rows}
