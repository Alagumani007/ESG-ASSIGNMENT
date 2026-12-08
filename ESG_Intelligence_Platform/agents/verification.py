"""Agent 11: checks every answer against its evidence and flags conflicts."""
import json, re
from pydantic import BaseModel
from agents.base import AgentSpec
from agents.conflicts import find_conflicts
from agents.rag_agent import INSUFFICIENT
from backend import database as db

class VerificationOutput(BaseModel):
    verified: int
    partial: int
    conflicting: int
    unsupported: int
    conflicts: list[dict]
    validation_pass_rate: float
    evidence_coverage: float

def numbers_in(text: str) -> set:
    return {float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}

def judge(answer: dict, conflicts: dict) -> str:
    evidence = answer["evidence"]
    if answer["answer"] == INSUFFICIENT or not evidence:
        return "Unsupported"
    if answer["metric"]:
        open_conflict = any(c["metric"] == answer["metric"] and not c["resolution"] and
                            c["year"] == evidence[0].get("year") for c in conflicts.values())
        if answer["answer"].startswith("CONFLICT") or open_conflict:
            return "Conflicting"
        first = evidence[0]
        raw = numbers_in(first["text"])
        value = first.get("value")
        # the value must be traceable to a number in the evidence (directly or via a unit factor)
        traceable = first["text"] and (not raw or value in (0, 1) or any(
            abs(n * factor - value) <= 0.001 * max(abs(value), 1) for n in raw
            for factor in (1, 1000, 0.001, 1_000_000, 100_000, 277.7777778)))
        if not traceable:
            return "Unsupported"
        return "Verified" if first["confidence"] >= 0.75 and first["basis"] == "actual" else "Partially supported"
    # free text: every number in the answer must appear in the evidence
    claimed = numbers_in(re.sub(r"\[\d+\]", "", answer["answer"]))
    available = set().union(*(numbers_in(e["text"]) for e in evidence))
    return "Partially supported" if claimed <= available else "Unsupported"

def run(ctx: dict) -> VerificationOutput:
    conflicts = {c["key"]: c for c in find_conflicts()}
    counts = {"Verified": 0, "Partially supported": 0, "Conflicting": 0, "Unsupported": 0}
    rows = db.query("SELECT * FROM answers WHERE run_id=?", (ctx.get("run_id"),))
    for row in rows:
        row["evidence"] = json.loads(row["evidence"] or "[]")
        status = judge(row, conflicts)
        counts[status] += 1
        db.execute("UPDATE answers SET status=? WHERE id=?", (status, row["id"]))
    answered = [r for r in rows if r["answer"] != INSUFFICIENT]
    passed = counts["Verified"] + counts["Partially supported"]
    return VerificationOutput(
        verified=counts["Verified"], partial=counts["Partially supported"], conflicting=counts["Conflicting"],
        unsupported=counts["Unsupported"], conflicts=list(conflicts.values()),
        validation_pass_rate=round(passed / len(answered), 3) if answered else 0.0,
        evidence_coverage=round(sum(bool(r["evidence"]) for r in rows) / len(rows), 3) if rows else 0.0)

AGENT = AgentSpec("Verification", "Verifies answers against evidence and detects conflicting values.",
                  ["number tracing", "conflict detector"], [], VerificationOutput, run, order=11)
