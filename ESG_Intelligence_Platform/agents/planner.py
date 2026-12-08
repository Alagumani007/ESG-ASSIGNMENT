"""Agent 2: turns an objective into an ordered execution plan."""
import re
from pydantic import BaseModel
from agents.base import AgentSpec
from backend import database as db

class PlanOutput(BaseModel):
    plan: list[str]
    reasons: dict[str, str]
    method: str

def run(ctx: dict) -> PlanOutput:
    objective = ctx.get("objective", "").lower()
    reasons: dict[str, str] = {}
    pending = db.query("SELECT COUNT(*) n FROM documents WHERE status!='extracted'")[0]["n"]
    if pending:
        reasons["Document Extraction"] = f"{pending} document(s) not yet extracted"
    reasons["ESG Mapping"] = "classify evidence into E, S and G"
    wants_web = bool(ctx.get("urls")) or ctx.get("use_web") or re.search(r"\b(web|online|research|peer|public)\b", objective)
    if wants_web:
        reasons["Research"] = "find gaps and form research queries"
        reasons["Web Search"] = "web research requested"
        reasons["Web Scraping"] = "read the pages that were found or supplied"
    reasons["RAG"] = "retrieve evidence and fill the questionnaire"
    reasons["Calculation"] = "deterministic emissions and intensity KPIs"
    reasons["Compliance"] = "screen disclosures against selected frameworks"
    reasons["Verification"] = "check answers against evidence and detect conflicts"
    reasons["Report Generation"] = "produce PDF and Excel report"
    return PlanOutput(plan=list(reasons), reasons=reasons, method="rule-based planner")

AGENT = AgentSpec("Planner", "Breaks the objective into steps and chooses the agents needed.",
                  ["database"], ["objective"], PlanOutput, run, order=2)
