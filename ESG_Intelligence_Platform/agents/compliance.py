"""Agent 10: screening that separates a missing disclosure from a potential non-compliance."""
import json
from pydantic import BaseModel
from agents.base import AgentSpec
from agents.rag_agent import load_facts
from document_processing.metric_extractor import METRICS
import config

DISCLAIMER = "Automated screening only. This is not legal advice, assurance or certification."

class ComplianceOutput(BaseModel):
    findings: list[dict]
    summary: dict[str, int]
    disclaimer: str

def load_frameworks() -> dict:
    return json.loads((config.ROOT / "config" / "frameworks.json").read_text(encoding="utf-8"))["frameworks"]

def run(ctx: dict) -> ComplianceOutput:
    facts, frameworks = load_facts(), load_frameworks()
    findings = []
    for name in ctx.get("frameworks") or ["BRSR", "GRI"]:
        for rule in frameworks.get(name, []):
            matches = [f for f in facts if f["metric"] == rule["metric"]]
            if not rule["applicable"]:
                result = "Not applicable"
            elif not rule["material"]:
                result = "Not material"
            elif not matches:
                result = "Missing disclosure"
            elif rule.get("required_policy") and all(f["value"] == 0 for f in matches):
                result = "Potential non-compliance"       # evidence explicitly says it is absent
            elif rule.get("required_policy") and any(f["value"] == 0 for f in matches):
                result = "Needs review"
            else:
                result = "Disclosed"
            findings.append({"framework": name, "code": rule["code"], "requirement": METRICS[rule["metric"]]["label"],
                             "result": result,
                             "evidence": f"{matches[0]['document']} | {matches[0]['location']}" if matches else ""})
    summary: dict = {}
    for f in findings:
        summary[f["result"]] = summary.get(f["result"], 0) + 1
    return ComplianceOutput(findings=findings, summary=summary, disclaimer=DISCLAIMER)

AGENT = AgentSpec("Compliance", "Maps disclosures to frameworks after applicability and materiality checks.",
                  ["framework mapping JSON"], [], ComplianceOutput, run, order=10)
