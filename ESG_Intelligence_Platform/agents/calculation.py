"""Agent 9: deterministic emissions and intensity KPIs. Conflicted inputs are never silently picked."""
from pydantic import BaseModel
from agents.base import AgentSpec
from agents.conflicts import find_conflicts
from agents.rag_agent import load_facts
from calculations.carbon_calculator import calculate
from calculations.unit_converter import convert

ACTIVITIES = ["electricity", "diesel", "petrol", "natural_gas", "lpg", "waste_landfilled"]

class CalculationOutput(BaseModel):
    calculations: list[dict]
    totals: list[dict]
    intensities: list[dict]
    skipped: list[str]

def select_values(metric: str, facts: list, conflicts: dict) -> tuple[dict, list]:
    """One value per year: a company total if present, otherwise the sum of facilities."""
    chosen, skipped = {}, []
    by_year: dict = {}
    for f in facts:
        if f["metric"] == metric:
            by_year.setdefault(f["year"], {}).setdefault(f["facility"], []).append(f)
    for year, places in by_year.items():
        keys = [None] if None in places else list(places)
        total, sources, blocked = 0.0, [], False
        for place in keys:
            conflict = conflicts.get(f"{metric}|{year}|{place}")
            best = max(places[place], key=lambda f: f["confidence"])
            if conflict and not conflict["resolution"]:
                blocked = True
            value = conflict["resolution"]["value"] if conflict and conflict["resolution"] else best["value"]
            total += value
            sources.append(f"{best['document']} | {best['location']}")
        if blocked:
            skipped.append(f"{metric} {year}: unresolved conflict, awaiting human review")
        else:
            chosen[year] = (total, places[keys[0]][0]["unit"], sources)
    return chosen, skipped

def run(ctx: dict) -> CalculationOutput:
    facts = load_facts()
    conflicts = {c["key"]: c for c in find_conflicts()}
    calculations, skipped = [], []
    for activity in ACTIVITIES:
        values, blocked = select_values(activity, facts, conflicts)
        skipped += blocked
        for year, (value, unit, sources) in values.items():
            try:
                calculations.append({**calculate(activity, value, unit, year), "sources": sources})
            except ValueError as error:
                skipped.append(f"{activity} {year}: {error}")
    market = ctx.get("market_factor")                      # market-based Scope 2 needs a supplier factor
    if market:
        values, _ = select_values("electricity", facts, conflicts)
        for year, (value, unit, sources) in values.items():
            result = calculate("electricity", value, unit, year, market, ctx.get("market_source", ""))
            calculations.append({**result, "scope": "Scope 2 (market)", "sources": sources})
    else:
        skipped.append("Scope 2 market-based: no supplier or contract emission factor supplied")
    totals: dict = {}
    for c in calculations:
        totals[(c["year"], c["scope"])] = totals.get((c["year"], c["scope"]), 0) + c["tco2e"]
    total_rows = [{"year": y, "scope": s, "tco2e": round(v, 3)} for (y, s), v in sorted(totals.items(), key=str)]
    intensities = []
    for base, label in (("revenue", "INR crore revenue"), ("employees", "employee")):
        values, _ = select_values(base, facts, conflicts)
        for year, (amount, _, _) in values.items():
            emitted = sum(r["tco2e"] for r in total_rows
                          if r["year"] == year and r["scope"] in ("Scope 1", "Scope 2 (location)"))
            if amount and emitted:
                intensities.append({"year": year, "kpi": f"tCO2e (Scope 1+2) per {label}",
                                    "value": round(emitted / amount, 4), "formula": f"{emitted:,.3f} / {amount:,.0f}"})
    return CalculationOutput(calculations=calculations, totals=total_rows, intensities=intensities, skipped=skipped)

AGENT = AgentSpec("Calculation", "Scope 1, 2, 3 and intensity KPIs with versioned emission factors. No LLM arithmetic.",
                  ["unit converter", "emission factor table"], [], CalculationOutput, run, order=9)
