"""Harder check: sentences worded differently from the sample documents.
Run: python -m evaluation.holdout"""
from document_processing.metric_extractor import from_text

CASES = [
    ("Our plants drew 12.5 GWh of grid electricity during FY2023-24.", "electricity", 12_500_000),
    ("Electricity purchased: 8,40,000 kWh.", "electricity", 840000),
    ("We withdrew 1.2 million m3 of water.", "water", 1_200_000),
    ("HSD consumed stood at 42 kL.", "diesel", 42000),
    ("Scope 1 emissions amounted to 1,830 tCO2e.", "scope1", 1830),
    ("Scope 2 emissions: 5,210 tCO2e (FY2024-25).", "scope2", 5210),
    ("The organisation generated 2,150 MT of waste.", "waste", 2150),
    ("At year end the headcount was 3,482.", "employees", 3482),
    ("Of all our people, 27.5% are women.", "female_pct", 27.5),
    ("Electricity use fell 8% to 910 MWh.", "electricity", 910000),
    ("Renewable sources supplied 36% of our power; renewable energy share rose.", "renewable_pct", 36),
    ("There were 2 fatalities during the year.", "fatalities", 2),
    ("Water consumption (in kilolitres) was 55,000.", "water", 55000),
    ("Each employee received 18.5 training hours on average.", "training_hours", 18.5),
    ("LTIFR improved from 0.61 to 0.38.", "ltifr", 0.38),
]

def score() -> tuple[int, list]:
    missed = [text for text, metric, value in CASES
              if not any(f["metric"] == metric and abs(f["value"] - value) < 0.01 for f in from_text(text, "p", None))]
    return len(CASES) - len(missed), missed

if __name__ == "__main__":
    correct, missed = score()
    print(f"Held-out sentence accuracy: {correct}/{len(CASES)} = {correct / len(CASES):.0%}")
    for text in missed:
        print("  missed:", text)
