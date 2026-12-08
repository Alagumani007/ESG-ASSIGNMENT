"""Agent 7: classifies chunks into E/S/G and maps questions to metrics."""
import re
from pydantic import BaseModel
from sklearn.feature_extraction.text import TfidfVectorizer
from agents.base import AgentSpec
from backend import database as db
from document_processing.metric_extractor import METRICS, alias_in, match_metric

KEYWORDS = {"Environmental": ["emission", "energy", "water", "waste", "climate", "diesel", "electricity", "renewable", "environment"],
            "Social": ["employee", "safety", "injury", "training", "diversity", "women", "human rights", "community", "fatal"],
            "Governance": ["board", "director", "corruption", "whistle", "audit", "governance", "ethics", "compliance"]}
CONCEPTS = {"electricity": "how much power energy drawn from grid units", "water": "water drawn withdrawn consumed",
            "employees": "how many people staff work", "female_pct": "proportion of staff who are women female",
            "ltifr": "injuries per million hours safety frequency", "fatalities": "deaths at work",
            "waste": "solid hazardous waste produced", "policy_anticorruption": "bribery corruption ethics policy",
            "policy_whistleblower": "report concerns anonymously grievance misconduct",
            "training_hours": "learning development hours", "revenue": "sales income turnover"}

def classify(text: str) -> str:
    lowered = text.lower()
    scores = {name: sum(lowered.count(k) for k in words) for name, words in KEYWORDS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] else "Other"

_ids = list(METRICS)
_corpus = [" ".join(METRICS[m]["aliases"]) + " " + METRICS[m]["label"] + " " + CONCEPTS.get(m, "") for m in _ids]
_vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
_matrix = _vectorizer.fit_transform(_corpus)

def map_question(question: str) -> tuple[str | None, float]:
    """Exact alias first, then similarity to metric descriptions."""
    lowered = question.lower()
    metric, _ = match_metric(lowered)
    if metric:
        # a qualifier about another subject means the question asks for something we do not hold
        if re.search(r"\b(supplier|customer|target|forecast|budget|plan to|by 20[3-9]\d)", lowered):
            return None, 0.0
        if metric in ("female_pct", "employees") and alias_in("board", lowered):
            return "board_female_pct", 0.9
        return metric, 0.95
    scores = (_matrix @ _vectorizer.transform([question]).T).toarray().ravel()
    best = int(scores.argmax())
    return (_ids[best], float(scores[best])) if scores[best] >= 0.25 else (None, float(scores[best]))

class MappingOutput(BaseModel):
    environmental: int
    social: int
    governance: int
    metrics_found: list[str]

def run(ctx: dict) -> MappingOutput:
    for item in db.query("SELECT id, text FROM chunks"):
        db.execute("UPDATE chunks SET category=? WHERE id=?", (classify(item["text"]), item["id"]))
    counts = {r["category"]: r["n"] for r in db.query("SELECT category, COUNT(*) n FROM chunks GROUP BY category")}
    found = [r["metric"] for r in db.query("SELECT DISTINCT metric FROM facts")]
    return MappingOutput(environmental=counts.get("Environmental", 0), social=counts.get("Social", 0),
                         governance=counts.get("Governance", 0), metrics_found=found)

AGENT = AgentSpec("ESG Mapping", "Classifies evidence into E, S and G and maps questions to ESG indicators.",
                  ["keyword rules", "TF-IDF similarity"], [], MappingOutput, run, order=7)
