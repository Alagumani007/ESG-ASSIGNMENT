"""Agent 3: looks at what is missing and prepares research queries and framework references."""
from pydantic import BaseModel
from agents.base import AgentSpec
from backend import database as db
from document_processing.metric_extractor import METRICS

REFERENCES = ["https://www.globalreporting.org/standards/", "https://ghgprotocol.org/corporate-standard",
              "https://www.ifrs.org/issued-standards/ifrs-sustainability-standards-navigator/"]

class ResearchOutput(BaseModel):
    missing_metrics: list[str]
    queries: list[str]
    reference_sources: list[str]

def run(ctx: dict) -> ResearchOutput:
    found = {r["metric"] for r in db.query("SELECT DISTINCT metric FROM facts")}
    missing = [m for m in METRICS if m not in found]
    company = ctx.get("company", "").strip()
    queries = [f"{company} sustainability report", f"{company} BRSR ESG disclosure"] if company else []
    queries += [f"{METRICS[m]['label']} ESG reporting" for m in missing[:2]]
    return ResearchOutput(missing_metrics=missing, queries=queries, reference_sources=REFERENCES)

AGENT = AgentSpec("Research", "Identifies information gaps and plans what to research.",
                  ["database"], ["company"], ResearchOutput, run, order=3)
