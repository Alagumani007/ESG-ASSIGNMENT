"""Rule-based metric extraction: value, unit, year, facility, location, confidence."""
import json, re
import config
from calculations.unit_converter import UNITS

METRICS = json.loads((config.ROOT / "config" / "metrics.json").read_text(encoding="utf-8"))
ALIASES = sorted(((a, m) for m, d in METRICS.items() for a in d["aliases"]), key=lambda x: -len(x[0]))
YEAR_RE = re.compile(r"\bFY\s?(\d{4}|\d{2})(?:\s?[-–/]\s?(\d{4}|\d{2}))?\b|\b(20\d{2})(?:\s?[-–]\s?(\d{2}))?\b", re.I)
UNIT_PATTERN = "|".join(re.escape(u) for u in sorted(UNITS, key=len, reverse=True) if u != "l") + "|L"
NUMBER_RE = re.compile(r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)(?:\s*(million|lakh)\b)?\s*(" + UNIT_PATTERN + r")?(?![\w])", re.I)
FACILITY_RE = re.compile(r"\b([A-Z][a-z]+(?:\s[A-Z][a-z]+)?)\s+(?:plant|facility|site|campus|unit|factory)\b", re.I)
FACILITY_HEADERS = ("facility", "site", "location", "plant", "unit name")
NEGATIONS = ("does not have", "no formal", "not yet adopted", "has not adopted", "not in place", "no policy", "has not established")

def alias_in(alias: str, text: str) -> bool:
    return re.search(r"(?<![a-z])" + re.escape(alias) + r"(?![a-z])", text) is not None

def match_metric(text: str) -> tuple[str | None, str | None]:
    lowered = text.lower()
    for alias, metric in ALIASES:
        if alias_in(alias, lowered):
            return metric, alias
    return None, None

def find_year(text: str) -> str | None:
    match = YEAR_RE.search(text or "")
    if not match:
        return None
    fy_start, fy_end, plain, plain_end = match.groups()
    if plain:
        return f"FY{plain}-{plain_end}" if plain_end else plain
    start = int(fy_start) + (2000 if len(fy_start) == 2 else 0)
    if fy_end:
        return f"FY{start}-{int(fy_end) % 100:02d}"
    return f"FY{start - 1}-{start % 100:02d}"           # Indian 'FY25' means FY2024-25

def find_facility(text: str) -> str | None:
    match = FACILITY_RE.search(text or "")
    if not match:
        return None
    words = [w for w in match.group(1).split() if w.lower() not in ("the", "our", "at", "each", "this", "every", "a")]
    return " ".join(words).title() if words else None

def basis_of(text: str) -> str:
    return "estimated" if re.search(r"\bestimat|\bapprox|\bprovisional", text, re.I) else "actual"

def normalise(metric: str, value: float, unit: str | None) -> tuple[float, str, bool]:
    """Return (value, unit, unit_was_found). Unknown units are kept, never converted by guesswork."""
    target = METRICS[metric]["unit"]
    if not unit:
        return value, target, False
    key = unit.strip().lower()
    if target == "L" and key in ("kl", "m3"):
        return value * 1000, "L", True
    if target == "kL" and key in ("litres", "liters", "l"):
        return value / 1000, "kL", True
    if target == "m3" and key in ("m3", "m³", "kl"):
        return value, "m3", True
    if key in UNITS and UNITS[key][0] == target:
        return value * UNITS[key][1], target, True
    return value, unit, True

def make_fact(metric, number, unit, year, facility, location, evidence, confidence, multiplier=None):
    value = float(str(number).replace(",", ""))
    value *= {"million": 1_000_000, "lakh": 100_000}.get((multiplier or "").lower(), 1)
    value, canonical, had_unit = normalise(metric, value, unit)
    needs_unit = METRICS[metric]["unit"] not in ("count", "rate", "hours")
    if needs_unit and not had_unit:
        confidence -= 0.25
    return {"metric": metric, "category": METRICS[metric]["category"], "value": round(value, 4), "unit": canonical,
            "raw_value": str(number), "raw_unit": unit or "", "year": year, "facility": facility,
            "location": location, "evidence": evidence[:400], "confidence": round(max(confidence, 0.2), 2),
            "basis": basis_of(evidence)}

def policy_fact(metric, location, sentence, year):
    present = not any(n in sentence.lower() for n in NEGATIONS)
    return {"metric": metric, "category": METRICS[metric]["category"], "value": 1.0 if present else 0.0,
            "unit": "policy", "raw_value": "Yes" if present else "No", "raw_unit": "", "year": year,
            "facility": None, "location": location, "evidence": sentence[:400], "confidence": 0.75, "basis": "actual"}

def from_text(text: str, location: str, default_year: str | None) -> list[dict]:
    facts = []
    joined = re.sub(r"(?<![.:;])\n(?=[a-z(\d])", " ", text)      # re-join wrapped PDF lines
    for sentence in re.split(r"(?<=[.;])\s+(?=[A-Z])|\n", joined):
        lowered = sentence.lower()
        for metric, data in METRICS.items():
            if data["unit"] == "policy" and any(alias_in(a, lowered) for a in data["aliases"]) and len(sentence) > 30:
                facts.append(policy_fact(metric, location, sentence, find_year(sentence) or default_year))
        metric, alias = match_metric(sentence)
        if not metric or METRICS[metric]["unit"] == "policy":
            continue
        # drop years and 'Scope 1/2/3' so they are not read as values
        cleaned = YEAR_RE.sub(" ", re.sub(r"scope\s*[123]", "scope", sentence, flags=re.I))
        position = cleaned.lower().find(re.sub(r"scope\s*[123]", "scope", alias))
        numbers = list(NUMBER_RE.finditer(cleaned))
        wanted = METRICS[metric]["unit"]
        with_unit = [n for n in numbers if n.group(3) and normalise(metric, 1, n.group(3))[1] == wanted]
        if wanted in ("count", "rate", "hours"):
            candidates = [n for n in numbers if not n.group(3)]
        else:
            candidates = with_unit
        if not candidates:
            continue
        after = [n for n in candidates if n.start() >= position]
        number = after[0] if after else candidates[-1]
        facts.append(make_fact(metric, number.group(1), number.group(3), find_year(sentence) or default_year,
                               find_facility(sentence), location, sentence.strip(), 0.85, number.group(2)))
    return facts

def from_table(rows: list, location: str, default_year: str | None) -> list[dict]:
    """Handles 'Metric | Unit | FY.. | FY..' and 'Facility | Year | Metric columns' layouts."""
    facts, header = [], None
    for reference, cells in rows:
        texts = ["" if c is None else str(c).strip() for c in cells]
        numeric = [bool(re.fullmatch(r"-?\d[\d,]*(\.\d+)?\s*%?", t)) and not re.fullmatch(r"20\d\d", t) for t in texts]
        if not any(numeric):
            if sum(bool(t) for t in texts) >= 2:
                header = texts
            continue
        if header is None:
            continue
        low = [h.lower() for h in header]
        unit_col = next((i for i, h in enumerate(low) if h in ("unit", "units", "uom")), None)
        facility_col = next((i for i, h in enumerate(low) if any(k in h for k in FACILITY_HEADERS)), None)
        year_col = next((i for i, h in enumerate(low) if h in ("year", "period", "financial year", "reporting year")), None)
        facility = texts[facility_col] if facility_col is not None else None
        if facility and facility.lower() in ("total", "company", "all", "company total"):
            facility = None
        row_year = find_year(texts[year_col]) if year_col is not None else None
        label_index = next((i for i, t in enumerate(texts) if t and not numeric[i] and match_metric(t)[0]), None)
        evidence_for = lambda i: f"{' | '.join(header)} || {' | '.join(texts)}"
        for i, text in enumerate(texts):
            if not numeric[i] or i in (unit_col, year_col, facility_col):
                continue
            column = header[i] if i < len(header) else ""
            header_unit = re.search(r"\(([^)]+)\)", column)
            if label_index is not None:                      # metrics in rows
                metric = match_metric(texts[label_index])[0]
                unit = texts[unit_col] if unit_col is not None else None
                label_unit = re.search(r"\(([^)]+)\)", texts[label_index])
                unit = unit or (header_unit or label_unit) and (header_unit or label_unit).group(1)
                year = find_year(column) or row_year or default_year
            else:                                            # metrics in columns
                bare = re.sub(r"\(.*?\)", "", column).strip().lower()      # e.g. header "Water (m3)"
                metric = {"water": "water"}.get(bare) or match_metric(column)[0]
                unit = header_unit.group(1) if header_unit else None
                year = row_year or default_year
            if not metric or METRICS[metric]["unit"] == "policy":
                continue
            if "%" in text:
                unit = "%"
            facts.append(make_fact(metric, text.rstrip("% "), unit, year, facility,
                                   f"{location}, {reference}", evidence_for(i), 0.95))
    return facts

def extract(blocks: list, default_year: str | None = None) -> list[dict]:
    facts = []
    for block in blocks:
        if block["rows"]:
            facts += from_table(block["rows"], block["location"], default_year)
        else:
            facts += from_text(block["text"], block["location"], default_year)
    return facts
