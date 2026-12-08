"""Deterministic unit conversion to one canonical unit per quantity."""
# unit alias -> (canonical unit, multiplier)
UNITS = {
    "kwh": ("kWh", 1), "mwh": ("kWh", 1000), "gwh": ("kWh", 1_000_000), "gj": ("kWh", 277.7777778),
    "kl": ("kL", 1), "m3": ("kL", 1), "m³": ("kL", 1), "cubic metres": ("kL", 1), "cubic meters": ("kL", 1),
    "megalitres": ("kL", 1000), "ml": ("kL", 1000),   # 'ML' in ESG reports means megalitre
    "litres": ("L", 1), "liters": ("L", 1), "litre": ("L", 1), "liter": ("L", 1), "l": ("L", 1),
    "kg": ("t", 0.001), "tonnes": ("t", 1), "tonne": ("t", 1), "tons": ("t", 1), "mt": ("t", 1), "t": ("t", 1),
    "tco2e": ("tCO2e", 1), "tco2": ("tCO2e", 1), "mtco2e": ("tCO2e", 1), "kgco2e": ("tCO2e", 0.001),
    "%": ("%", 1), "percent": ("%", 1),
    "inr crore": ("INR crore", 1), "crore": ("INR crore", 1),
}

def convert(value: float, unit: str, target: str) -> float:
    """Convert value into the target unit; raise if the units are incompatible."""
    unit_key = unit.strip().lower()
    if unit_key == target.lower():
        return value
    # volumes: litres <-> kilolitres/m3
    if unit_key in ("kl", "m3", "m³") and target == "L":
        return value * 1000
    if unit_key in ("litres", "liters", "litre", "liter", "l") and target in ("kL", "m3"):
        return value / 1000
    if target == "m3" and unit_key in ("kl", "m3", "m³", "cubic metres", "cubic meters"):
        return value
    if unit_key not in UNITS or UNITS[unit_key][0] != target:
        raise ValueError(f"Cannot convert '{unit}' to '{target}'")
    return value * UNITS[unit_key][1]
