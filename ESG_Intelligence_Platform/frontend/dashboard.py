"""All dashboard pages."""
import ast, json
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st
import config
from agents import orchestrator, registry
from agents.calculation import run as recalculate
from agents.conflicts import find_conflicts
from agents.rag_agent import answer_questions, load_facts
from backend import database as db, llm
from backend.ingestion import save_upload
from backend.questionnaire import default_questions, parse
from calculations.carbon_calculator import calculate, load_factors
from document_processing.metric_extractor import METRICS
from frontend.components import ICONS, latest_run, run_answers, run_state, table

GREENS = ["#14532d", "#16a34a", "#86efac", "#65a30d"]

def fact_rows(category=None):
    return [{"Indicator": METRICS[f["metric"]]["label"], "Value": f["raw_value"] if f["unit"] == "policy" else f["value"],
             "Unit": f["unit"], "Year": f["year"], "Facility": f["facility"] or "Company", "Basis": f["basis"],
             "Confidence": f["confidence"], "Document": f["document"], "Page / cell": f["location"]}
            for f in load_facts() if not category or f["category"] == category]

def run_with_progress(action):
    with st.status("Running agents...", expanded=True) as status:
        result = action(lambda name, state: st.write(f"{ICONS[state]} {name}: {state}"))
        ok = result["status"] == "completed"
        status.update(label=f"Run #{result['id']} {result['status']}", state="complete" if ok else "error")
    if ok:
        st.success("Workflow completed. See the other pages for results.")
    else:
        st.error(f"{result['failed_agent']} failed: {result['error']}. Press 'Resume' to continue from the checkpoint.")

def overview():
    st.title("ESG Overview")
    state, run, facts, answers = run_state(), latest_run(), load_facts(), run_answers()
    docs = db.query("SELECT * FROM documents WHERE source_type='primary'")
    cols = st.columns(4)
    cols[0].metric("Documents processed", sum(d["status"] == "extracted" for d in docs))
    for col, category in zip(cols[1:], ["Environmental", "Social", "Governance"]):
        col.metric(f"{category} data points", sum(f["category"] == category for f in facts))
    answered = sum(a["status"] != "Unsupported" for a in answers)
    cols = st.columns(4)
    cols[0].metric("Questions answered", f"{answered}/{len(answers)}")
    cols[1].metric("Evidence coverage", f"{state.get('evidence_coverage', 0):.0%}")
    cols[2].metric("Open conflicts", sum(not c["resolution"] for c in find_conflicts()))
    cols[3].metric("Disclosure gaps", state.get("summary", {}).get("Missing disclosure", 0))

    left, right = st.columns(2)
    with left:
        st.subheader("Carbon emissions (calculated)")
        if state.get("totals"):
            st.plotly_chart(px.bar(pd.DataFrame(state["totals"]), x="year", y="tco2e", color="scope",
                                   color_discrete_sequence=GREENS, labels={"tco2e": "tCO2e"}), width="stretch")
        else:
            st.info("Run the workflow to calculate emissions.")
    with right:
        st.subheader("Answer verification")
        if answers:
            counts = pd.Series([a["status"] for a in answers]).value_counts().reset_index()
            st.plotly_chart(px.pie(counts, names="index" if "index" in counts else counts.columns[0], values="count",
                                   hole=0.55, color_discrete_sequence=GREENS), width="stretch")
        else:
            st.info("No answers yet.")
    st.subheader("Latest agent status")
    if run:
        table(db.query("SELECT agent, status, attempt, duration_ms, error FROM agent_logs WHERE run_id=?", (run["id"],)))
    missing = [METRICS[m]["label"] for m in METRICS if m not in {f["metric"] for f in facts}]
    st.subheader("Missing information")
    st.write(", ".join(missing) if facts else "Upload documents and run the workflow first.")

def documents():
    st.title("Document Management")
    company = st.text_input("Company name", st.session_state.get("company", ""))
    st.session_state["company"] = company
    files = st.file_uploader(f"Upload PDF, DOCX, XLSX or CSV (max {config.MAX_FILE_MB} MB each)",
                             type=["pdf", "docx", "xlsx", "csv"], accept_multiple_files=True)
    left, right = st.columns(2)
    if left.button("Upload and extract", type="primary", disabled=not files):
        for file in files:
            try:
                _, new = save_upload(file.name, file.getvalue(), company)
                st.write(f"✅ {file.name}" if new else f"ℹ️ {file.name}: duplicate content, not counted again")
            except Exception as error:
                st.error(f"{file.name}: {error}")
        with st.spinner("Extracting..."):
            result = registry.load()["Document Extraction"].run({})
        st.success(f"{result.processed} extracted, {result.facts} data points, {len(result.failed)} failed")
        for failure in result.failed:
            st.error(failure)
    if right.button("Load synthetic sample documents"):
        for path in sorted((config.ROOT / "data" / "sample_documents").glob("Verdant_*")):
            save_upload(path.name, path.read_bytes(), company or "Verdant Components Ltd")
        st.session_state["company"] = company or "Verdant Components Ltd"
        result = registry.load()["Document Extraction"].run({})
        st.success(f"Sample data loaded ({result.processed} new documents). It is fictional test data.")
    docs = db.query("SELECT * FROM documents ORDER BY id")
    table(docs, ["id", "name", "file_type", "size_bytes", "source_type", "status", "error", "uploaded_at"],
          "No documents yet.")
    if docs:
        chosen = st.selectbox("Preview a document", docs, format_func=lambda d: f"{d['id']}. {d['name']}")
        try:
            for warning in ast.literal_eval(chosen["warnings"] or "[]"):
                st.warning(warning)
        except (ValueError, SyntaxError):
            pass
        for chunk in db.query("SELECT location, text FROM chunks WHERE doc_id=? LIMIT 8", (chosen["id"],)):
            with st.expander(chunk["location"]):
                st.text(chunk["text"])
        if st.button("Delete this document"):
            for sql in ("DELETE FROM facts WHERE doc_id=?", "DELETE FROM chunks WHERE doc_id=?", "DELETE FROM documents WHERE id=?"):
                db.execute(sql, (chosen["id"],))
            if chosen["file_type"] != "web":
                Path(chosen["path"]).unlink(missing_ok=True)
            st.rerun()

def analysis():
    st.title("ESG Analysis")
    for tab, category in zip(st.tabs(["Environmental", "Social", "Governance"]), ["Environmental", "Social", "Governance"]):
        with tab:
            table(fact_rows(category))
    st.subheader("Conflicts needing human review")
    conflicts = find_conflicts()
    if not conflicts:
        st.success("No conflicting values detected.")
    for c in conflicts:
        title = f"{METRICS[c['metric']]['label']} | {c['year']} | {c['facility']}: {', '.join(f'{v:,}' for v in c['values'])}"
        with st.expander(("✅ " if c["resolution"] else "🟠 ") + title):
            st.write(f"**Likely cause:** {c['reason']}")
            for source in c["sources"]:
                st.write("-", source)
            if c["resolution"]:
                st.success(f"Resolved to {c['resolution']['value']:,} by {c['resolution']['reviewer']}: {c['resolution']['reason']}")
                continue
            st.info(c["request"])
            with st.form(c["key"]):
                value = st.selectbox("Confirmed value", c["values"])
                reviewer, reason = st.text_input("Reviewer name"), st.text_input("Evidence or reason")
                if st.form_submit_button("Record decision"):
                    if not reviewer or not reason:
                        st.error("Reviewer and reason are required.")
                    else:
                        db.execute("INSERT OR REPLACE INTO resolutions VALUES(?,?,?,?,?)",
                                   (c["key"], value, reviewer, reason, db.now()))
                        db.insert("approvals", target=f"conflict {c['key']}", action=f"resolved to {value}",
                                  reviewer=reviewer, comment=reason, created_at=db.now())
                        st.rerun()

def questionnaire():
    st.title("Questionnaire Auto-fill")
    uploaded = st.file_uploader("Upload your own questionnaire (CSV/XLSX, any column names)", type=["csv", "xlsx"])
    try:
        questions = parse(uploaded.name, uploaded.getvalue()) if uploaded else default_questions()
    except Exception as error:
        st.error(str(error))
        return
    st.session_state["questions"] = questions
    st.caption(f"{len(questions)} questions loaded. They are answered when you run the workflow on the AI Agents page.")
    with st.form("ask"):
        single = st.text_input("Ask one question now")
        if st.form_submit_button("Answer") and single.strip():
            result = answer_questions([single.strip()])[0]
            st.write(f"**{result['answer']}**")
            st.caption(f"Method: {result['method']} | confidence {result['confidence']}")
            for e in result["evidence"]:
                st.write(f"📄 {e['document']} | {e['location']}")
                st.text(e["text"])
    st.subheader("Auto-filled answers (latest run)")
    rows = []
    for a in run_answers():
        evidence = json.loads(a["evidence"])
        rows.append({"ID": a["qid"], "Question": a["question"], "Answer": a["answer"],
                     "Status": f"{ICONS.get(a['status'], '')} {a['status']}", "Confidence": a["confidence"],
                     "Source": evidence[0]["document"] if evidence else "",
                     "Page / sheet": evidence[0]["location"] if evidence else "", "Approval": a["approval"]})
    table(rows, empty="Run the workflow to auto-fill the questionnaire.")
    if rows:
        st.download_button("Download answers (CSV)", pd.DataFrame(rows).to_csv(index=False), "answers.csv")

def agents_page():
    st.title("AI Agents and Workflow")
    specs = registry.load()
    st.caption("LLM: " + (f"{config.LLM_MODEL} configured" if llm.available() else
                          "not configured - rule-based and extractive methods are used"))
    objective = st.text_input("Objective", "Analyse the documents, answer the questionnaire and produce an ESG report")
    frameworks = st.multiselect("Frameworks", ["BRSR", "GRI", "IFRS S2", "ESRS"], ["BRSR", "GRI"])
    use_web = st.checkbox("Include web research (needs internet)")
    urls = st.text_area("Public web pages to read (optional, one per line)")
    fail = st.selectbox("Failure demo: force one agent to fail", ["None"] + [n for n in specs if n not in ("Orchestrator", "Planner")])
    run = latest_run()
    left, right = st.columns(2)
    if left.button("Run workflow", type="primary"):
        inputs = {"objective": objective, "company": st.session_state.get("company", ""), "frameworks": frameworks,
                  "use_web": use_web, "urls": [u.strip() for u in urls.splitlines() if u.strip()][:5],
                  "questions": st.session_state.get("questions") or default_questions()}
        if fail != "None":
            inputs["fail_agent"] = fail
        run_with_progress(lambda progress: orchestrator.start_run(inputs, progress))
    if right.button("Resume failed run", disabled=not run or run["status"] != "failed"):
        run_with_progress(lambda progress: orchestrator.resume_run(run["id"], progress))

    st.subheader("All 12 agents: status in the latest run")
    run = latest_run()
    logs = {l["agent"]: l for l in db.query("SELECT * FROM agent_logs WHERE run_id=? ORDER BY id", (run["id"],))} if run else {}
    status_rows = []
    for spec in specs.values():
        log = logs.get(spec.name, {})
        status = log.get("status") or ("not required by plan" if run and run["status"] == "completed" else "not run")
        if spec.name == "Orchestrator" and run:
            status = run["status"]
        status_rows.append({"Agent": spec.name, "Status": f"{ICONS.get(status, '▫️')} {status}",
                            "Started": log.get("started_at", run["started_at"] if run and spec.name == "Orchestrator" else ""),
                            "Finished": log.get("finished_at", run["finished_at"] if run and spec.name == "Orchestrator" else ""),
                            "Duration (ms)": log.get("duration_ms"), "Error": log.get("error", "")})
    table(status_rows)
    st.subheader("Execution history")
    runs = db.query("SELECT id, objective, status, failed_agent, started_at, finished_at FROM runs ORDER BY id DESC")
    table(runs, empty="No runs yet.")
    if runs:
        run_id = st.selectbox("Inspect run", [r["id"] for r in runs])
        logs = db.query("SELECT * FROM agent_logs WHERE run_id=? ORDER BY id", (run_id,))
        table(logs, ["agent", "status", "attempt", "started_at", "finished_at", "duration_ms", "error"])
        if logs:
            frame = pd.DataFrame(logs)
            frame["step"] = frame["agent"] + " #" + frame["attempt"].astype(str)
            frame["start_ms"] = frame["duration_ms"].cumsum() - frame["duration_ms"]
            figure = px.bar(frame, y="step", x="duration_ms", base="start_ms", color="status", orientation="h",
                            color_discrete_map={"success": "#14532d", "failed": "#dc2626"},
                            title="Execution timeline (milliseconds of agent time)")
            figure.update_yaxes(autorange="reversed", title="")
            st.plotly_chart(figure, width="stretch")
            with st.expander("Agent outputs"):
                for log in logs:
                    st.write(f"**{log['agent']}**")
                    st.code(log["summary"] or log["error"])
    st.subheader("LLM usage and cost")
    usage = db.query("""SELECT COUNT(*) calls, COALESCE(SUM(prompt_tokens),0) prompt_tokens,
        COALESCE(SUM(completion_tokens),0) completion_tokens, ROUND(COALESCE(AVG(latency_ms),0),1) avg_latency_ms,
        COALESCE(SUM(cost_usd),0) cost_usd, COALESCE(SUM(retries),0) retries,
        COALESCE(SUM(error!=''),0) errors FROM llm_calls""")
    table(usage)
    st.subheader("Agent registry")
    for spec in specs.values():
        with st.expander(f"{spec.order}. {spec.name}"):
            st.write(spec.description)
            st.write("**Tools:** " + ", ".join(spec.tools))
            st.json(spec.describe(), expanded=False)

def calculator():
    st.title("Carbon Calculator")
    st.latex(r"\text{Emissions} = \text{Activity Data} \times \text{Emission Factor}")
    units = {"electricity": ["kWh", "MWh", "GWh", "GJ"], "diesel": ["L", "kL"], "petrol": ["L", "kL"],
             "natural_gas": ["m3"], "lpg": ["L", "kL"], "waste_landfilled": ["t", "kg"]}
    activity = st.selectbox("Activity", list(units))
    cols = st.columns(3)
    quantity = cols[0].number_input("Quantity", min_value=0.0, value=1000.0)
    unit = cols[1].selectbox("Unit", units[activity])
    year = cols[2].selectbox("Year", ["FY2024-25", "FY2023-24"])
    custom = st.number_input("Custom factor, kgCO2e per base unit (0 = use documented table)", min_value=0.0, format="%.5f")
    source = st.text_input("Source of custom factor (required if used)")
    if st.button("Calculate", type="primary"):
        try:
            result = calculate(activity, quantity, unit, year, custom or None, source)
            st.metric(result["scope"], f"{result['tco2e']:,} tCO2e")
            st.code(result["formula"])
            st.caption(f"Source: {result['factor_source']} | {result['assumption']}")
        except ValueError as error:
            st.error(str(error))
    st.subheader("Calculations from your documents (latest run)")
    state = run_state()
    table(state.get("calculations", []), empty="Run the workflow first.")
    table(state.get("intensities", []), empty="Intensity KPIs need revenue or headcount.")
    for note in state.get("skipped", []):
        st.warning(note)
    with st.expander("Market-based Scope 2 (needs your supplier or contract factor)"):
        factor = st.number_input("kgCO2e per kWh", min_value=0.0, format="%.5f", key="mf")
        contract = st.text_input("Contract / certificate reference", key="ms")
        if st.button("Calculate market-based") and contract:
            table([c for c in recalculate({"market_factor": factor, "market_source": contract}).calculations
                   if c["scope"] == "Scope 2 (market)"])
    st.subheader(f"Emission factors (version {load_factors()['version']})")
    st.caption(load_factors()["note"])
    table(load_factors()["factors"])

def evidence():
    st.title("Evidence Explorer and Approvals")
    answers = run_answers()
    if not answers:
        st.info("Run the workflow first.")
    else:
        answer = st.selectbox("Question", answers, format_func=lambda a: f"{a['qid']}. {a['question']}")
        st.write(f"**Answer:** {answer['answer']}")
        st.write(f"**Status:** {ICONS.get(answer['status'], '')} {answer['status']} | **Confidence:** {answer['confidence']} "
                 f"| **Approval:** {answer['approval']}")
        st.subheader("Lineage")
        st.write(f"Question → Run #{answer['run_id']} → RAG agent ({answer['method']}) → source → evidence → "
                 "Verification agent → approval")
        for e in json.loads(answer["evidence"]):
            with st.container(border=True):
                st.write(f"📄 **{e['document']}** | {e['location']} | {e['source_type']} source")
                st.text(e["text"])
                for duplicate in e.get("duplicates", []):
                    st.caption(f"Duplicate (not independent confirmation): {duplicate}")
        related = [c for c in run_state().get("calculations", []) if c["activity"] == answer["metric"]]
        for c in related:
            st.code(c["formula"])
        with st.form("approve"):
            reviewer, comment = st.text_input("Reviewer name"), st.text_input("Comment")
            action = st.radio("Decision", ["approved", "rejected"], horizontal=True)
            if st.form_submit_button("Save decision"):
                if not reviewer:
                    st.error("Reviewer name is required.")
                elif action == "approved" and answer["status"] in ("Conflicting", "Unsupported"):
                    st.error("Conflicting or unsupported answers cannot be approved. Resolve them and rerun.")
                else:
                    db.execute("UPDATE answers SET approval=? WHERE id=?", (action, answer["id"]))
                    db.insert("approvals", target=f"run {answer['run_id']} {answer['qid']}", action=action,
                              reviewer=reviewer, comment=comment, created_at=db.now())
                    st.rerun()
    st.subheader("Approval history")
    table(db.query("SELECT * FROM approvals ORDER BY id DESC"), empty="No decisions recorded.")

def compliance():
    st.title("Compliance Screening")
    state = run_state()
    st.warning(state.get("disclaimer", "Automated screening only. Not legal certification."))
    if state.get("summary"):
        counts = pd.DataFrame(list(state["summary"].items()), columns=["Result", "Count"])
        st.plotly_chart(px.bar(counts, x="Result", y="Count", color_discrete_sequence=GREENS), width="stretch")
    table(state.get("findings", []), empty="Run the workflow first.")
    st.caption("Edit config/frameworks.json to change applicability and materiality.")

def reports():
    st.title("Reports")
    state = run_state()
    paths = [state.get("report_pdf"), state.get("report_excel")]
    if not all(p and Path(p).exists() for p in paths):
        st.info("Run the workflow to generate a report.")
        return
    if st.button("Regenerate with latest approvals"):
        registry.load()["Report Generation"].run(state)
        st.success("Report updated.")
    for path, label in zip(paths, ["Download PDF report", "Download Excel report"]):
        st.download_button(label, Path(path).read_bytes(), Path(path).name)

def settings():
    st.title("Settings and Evaluation")
    st.write(f"**LLM:** {'configured (' + config.LLM_MODEL + ')' if llm.available() else 'not configured'}")
    st.write(f"**Web search:** {'Tavily' if config.TAVILY_API_KEY else 'Wikipedia fallback'}")
    st.caption("Set keys in the .env file, then restart. Keys are never shown or stored in the database.")
    st.subheader("Evaluation on the ground-truth test set")
    if st.button("Run evaluation now", type="primary"):
        from evaluation.evaluate import evaluate
        with st.spinner("Evaluating..."):
            st.json(evaluate())
    st.subheader("Reset")
    if st.checkbox("I want to delete all documents, runs and history") and st.button("Reset database"):
        config.DB_PATH.unlink(missing_ok=True)
        for file in config.UPLOAD_DIR.glob("*"):
            file.unlink()
        st.rerun()

PAGES = {"Overview": overview, "Document Management": documents, "ESG Analysis": analysis,
         "Questionnaire": questionnaire, "AI Agents": agents_page, "Carbon Calculator": calculator,
         "Evidence Explorer": evidence, "Compliance": compliance, "Reports": reports, "Settings": settings}
