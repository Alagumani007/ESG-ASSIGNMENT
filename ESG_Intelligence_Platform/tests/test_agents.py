import json
from agents import orchestrator, registry
from backend import database as db
from backend.questionnaire import default_questions

INPUTS = {"objective": "test", "company": "Verdant", "frameworks": ["BRSR"]}

def test_registry_has_twelve_agents():
    assert len(registry.load()) == 12

def test_failure_then_resume(sample_documents):
    run = orchestrator.start_run({**INPUTS, "questions": default_questions(), "fail_agent": "Calculation"})
    assert run["status"] == "failed" and run["failed_agent"] == "Calculation"
    done_before = json.loads(run["completed"])
    run = orchestrator.resume_run(run["id"])
    assert run["status"] == "completed"
    for name in done_before:      # completed agents are not run again
        assert len(db.query("SELECT 1 FROM agent_logs WHERE run_id=? AND agent=?", (run["id"], name))) == 1

def test_conflict_is_flagged_not_picked(sample_documents):
    run = orchestrator.start_run({**INPUTS, "questions": ["How much water was consumed in FY2024-25?"]})
    answer = db.query("SELECT * FROM answers WHERE run_id=?", (run["id"],))[0]
    assert answer["status"] == "Conflicting" and "38,200" in answer["answer"] and "41,500" in answer["answer"]

def test_missing_vs_non_compliance(sample_documents):
    run = orchestrator.start_run({**INPUTS, "questions": []})
    results = {f["requirement"]: f["result"] for f in json.loads(run["state"])["findings"]}
    assert results["Human rights policy"] == "Potential non-compliance"
    assert results["Scope 1 emissions (reported)"] == "Missing disclosure"
