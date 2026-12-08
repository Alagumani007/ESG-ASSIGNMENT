"""Conflict detection shared by Calculation and Verification (not an agent)."""
from backend import database as db
from agents.rag_agent import load_facts

def find_conflicts() -> list[dict]:
    """Same metric, year and facility but values differ by more than 0.5% after unit conversion."""
    groups: dict[tuple, list] = {}
    for fact in load_facts():
        groups.setdefault((fact["metric"], fact["year"], fact["facility"]), []).append(fact)
    resolved = {r["conflict_key"]: r for r in db.query("SELECT * FROM resolutions")}
    conflicts = []
    for (metric, year, facility), facts in groups.items():
        values = [f["value"] for f in facts]
        if max(values) - min(values) <= 0.005 * max(abs(max(values)), 1e-9):
            continue
        key = f"{metric}|{year}|{facility}"
        reasons = []
        if len({f["basis"] for f in facts}) > 1:
            reasons.append("actual vs estimated")
        if len({f["raw_unit"].lower() for f in facts}) > 1:
            reasons.append("different source units")
        conflicts.append({
            "key": key, "metric": metric, "year": year, "facility": facility or "Company",
            "values": sorted(set(values)), "reason": ", ".join(reasons) or "values differ",
            "sources": [f"{f['document']} | {f['location']} | {f['value']:,} {f['unit']} ({f['basis']})" for f in facts],
            "request": "Please supply the invoice, meter log or signed statement that confirms the correct value.",
            "resolution": resolved.get(key)})
    return conflicts
