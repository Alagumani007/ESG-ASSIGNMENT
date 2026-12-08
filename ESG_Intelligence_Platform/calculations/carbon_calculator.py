"""Emissions = Activity data x Emission factor. Pure Python: no LLM does arithmetic here."""
import json
import config
from calculations.unit_converter import convert

def load_factors() -> dict:
    return json.loads((config.ROOT / "config" / "emission_factors.json").read_text(encoding="utf-8"))

def find_factor(activity: str, year: str | None = None) -> dict | None:
    """Year-specific factors (grid) must match the year exactly; others apply generally."""
    matches = [f for f in load_factors()["factors"] if f["activity"] == activity]
    for factor in matches:
        if factor.get("year") == year:
            return factor
    return next((f for f in matches if not f.get("year")), None)

def calculate(activity: str, quantity: float, unit: str, year: str | None = None,
              custom_factor: float | None = None, custom_source: str = "") -> dict:
    if quantity < 0:
        raise ValueError("Activity data cannot be negative")
    factor = find_factor(activity, year)
    if custom_factor is not None:
        if not custom_source.strip():
            raise ValueError("A custom factor needs a documented source")
        factor = {"id": "custom", "kgco2e_per_unit": custom_factor, "source": custom_source,
                  "unit": factor["unit"] if factor else unit, "scope": factor["scope"] if factor else "Custom",
                  "applicability": "User supplied"}
    if factor is None:
        raise ValueError(f"No documented emission factor for '{activity}' in {year or 'the given year'}")
    activity_in_factor_unit = convert(quantity, unit, factor["unit"])
    tonnes = activity_in_factor_unit * factor["kgco2e_per_unit"] / 1000
    return {"activity": activity, "year": year, "scope": factor["scope"], "tco2e": round(tonnes, 3),
            "formula": f"{activity_in_factor_unit:,.2f} {factor['unit']} x {factor['kgco2e_per_unit']} "
                       f"kgCO2e/{factor['unit']} / 1000 = {tonnes:,.3f} tCO2e",
            "factor_id": factor["id"], "factor_version": load_factors()["version"],
            "factor_source": factor["source"], "assumption": factor["applicability"]}
