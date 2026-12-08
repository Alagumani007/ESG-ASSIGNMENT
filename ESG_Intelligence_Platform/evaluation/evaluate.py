"""Measures accuracy on the synthetic ground-truth set in a throw-away database.
Run: python -m evaluation.evaluate"""
import json, tempfile, time
from pathlib import Path
import config

def evaluate() -> dict:
    original = (config.DB_PATH, config.UPLOAD_DIR, config.LLM_API_KEY)
    temp = Path(tempfile.mkdtemp())
    config.DB_PATH, config.UPLOAD_DIR, config.LLM_API_KEY = temp / "eval.db", temp / "uploads", ""
    try:
        from agents import orchestrator
        from agents.rag_agent import answer_questions
        from backend import database as db
        from backend.ingestion import save_upload
        from calculations.carbon_calculator import calculate
        truth = json.loads((config.ROOT / "data" / "ground_truth.json").read_text())
        for path in sorted((config.ROOT / "data" / "sample_documents").glob("Verdant_*")):
            save_upload(path.name, path.read_bytes())
        questions = [q["q"] for q in truth["questions"]]
        run = orchestrator.start_run({"objective": "evaluation", "company": "Verdant", "questions": questions,
                                      "frameworks": ["BRSR", "GRI"]})
        facts = db.query("SELECT metric, facility, value FROM facts")
        same = lambda f, t: f["metric"] == t[0] and f["facility"] == t[1] and abs(f["value"] - t[2]) < 0.01
        recall = sum(any(same(f, t) for f in facts) for t in truth["facts"]) / len(truth["facts"])
        precision = sum(any(same(f, t) for t in truth["facts"]) for f in facts) / max(len(facts), 1)
        answers = db.query("SELECT * FROM answers WHERE run_id=? ORDER BY id", (run["id"],))
        wrong = []
        for item, answer in zip(truth["questions"], answers):
            expect, text = item["expect"], answer["answer"]
            if expect in ("Yes", "No", "CONFLICT", "Insufficient evidence"):
                ok = text.startswith(expect)
            else:
                value = text.split(": ")[-1].split(" ")[0]
                ok = value == expect
            if not ok:
                wrong.append({"question": item["q"], "expected": expect, "got": text[:100]})
        calc_ok = sum(abs(calculate(a, q, u, y)["tco2e"] - e) < 0.01 for a, q, u, y, e in truth["calculations"])
        state = json.loads(run["state"])
        logs = db.query("SELECT status FROM agent_logs WHERE run_id=?", (run["id"],))
        start = time.perf_counter()
        stress = answer_questions((questions * 50)[:1000])
        return {
            "dataset": "synthetic (4 documents, 24 facts, 20 questions, 5 calculations); LLM off",
            "extraction_recall": round(recall, 3), "extraction_precision": round(precision, 3),
            "autofill_accuracy": round(1 - len(wrong) / len(truth["questions"]), 3),
            "evidence_coverage": state.get("evidence_coverage"),
            "validation_pass_rate": state.get("validation_pass_rate"),
            "calculation_correctness": round(calc_ok / len(truth["calculations"]), 3),
            "agent_success_rate": round(sum(l["status"] == "success" for l in logs) / len(logs), 3),
            "stress_test": f"{len(stress)} questions answered in {time.perf_counter() - start:.1f} s",
            "wrong_answers": wrong,
        }
    finally:
        config.DB_PATH, config.UPLOAD_DIR, config.LLM_API_KEY = original

if __name__ == "__main__":
    result = evaluate()
    (config.ROOT / "evaluation" / "results.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))
