"""Agent 1: runs the plan as a LangGraph graph with retries, logging, checkpoints and resume."""
import json, logging, time
from typing import TypedDict
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel
from agents.base import AgentSpec
from backend import database as db

log = logging.getLogger("orchestrator")
MAX_ATTEMPTS = 2

class GraphState(TypedDict):
    data: dict

class OrchestratorOutput(BaseModel):
    run_id: int
    status: str
    completed: list[str]

def execute_agent(spec: AgentSpec, data: dict, run_id: int) -> dict:
    """Run one agent with retry; every attempt is written to agent_logs."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        started, clock = db.now(), time.perf_counter()
        try:
            if data.get("fail_agent") == spec.name:
                raise RuntimeError("Simulated failure (switched on by the user for the recovery demo)")
            missing = [k for k in spec.inputs if k not in data]
            if missing:
                raise KeyError(f"missing inputs: {missing}")
            output = spec.output_model.model_validate(spec.run(data).model_dump()).model_dump()
            db.insert("agent_logs", run_id=run_id, agent=spec.name, status="success", attempt=attempt,
                      started_at=started, finished_at=db.now(),
                      duration_ms=round((time.perf_counter() - clock) * 1000, 1),
                      summary=json.dumps(output, default=str)[:1500], error="")
            return output
        except Exception as error:
            message = f"{type(error).__name__}: {error}"
            log.error("%s attempt %s failed: %s", spec.name, attempt, message)
            db.insert("agent_logs", run_id=run_id, agent=spec.name, status="failed", attempt=attempt,
                      started_at=started, finished_at=db.now(),
                      duration_ms=round((time.perf_counter() - clock) * 1000, 1), summary="", error=message)
            if attempt == MAX_ATTEMPTS:
                raise
    raise RuntimeError("unreachable")

def execute_plan(run_id: int, on_progress=None) -> dict:
    """Run the steps not yet completed. Used both for new runs and for resume."""
    from agents.registry import load
    registry = load()
    row = db.query("SELECT * FROM runs WHERE id=?", (run_id,))[0]
    plan, completed = json.loads(row["plan"]), json.loads(row["completed"])
    data = json.loads(row["state"])
    remaining = [name for name in plan if name not in completed]
    db.execute("UPDATE runs SET status='running', error='', failed_agent='' WHERE id=?", (run_id,))
    current = {"name": "Orchestrator"}

    def make_node(name):
        def node(state: GraphState):
            current["name"] = name
            if on_progress:
                on_progress(name, "running")
            merged = {**state["data"], **execute_agent(registry[name], state["data"], run_id)}
            completed.append(name)
            db.execute("UPDATE runs SET state=?, completed=? WHERE id=?",     # checkpoint
                       (json.dumps(merged, default=str), json.dumps(completed), run_id))
            if on_progress:
                on_progress(name, "success")
            return {"data": merged}
        return node

    try:
        if remaining:
            graph = StateGraph(GraphState)
            for name in remaining:
                graph.add_node(name, make_node(name))
            graph.add_edge(START, remaining[0])
            for first, second in zip(remaining, remaining[1:]):
                graph.add_edge(first, second)
            graph.add_edge(remaining[-1], END)
            graph.compile().invoke({"data": data})
        db.execute("UPDATE runs SET status='completed', finished_at=? WHERE id=?", (db.now(), run_id))
    except Exception as error:
        db.execute("UPDATE runs SET status='failed', failed_agent=?, error=?, finished_at=? WHERE id=?",
                   (current["name"], f"{type(error).__name__}: {error}", db.now(), run_id))
        if on_progress:
            on_progress(current["name"], "failed")
    return db.query("SELECT * FROM runs WHERE id=?", (run_id,))[0]

def start_run(inputs: dict, on_progress=None) -> dict:
    from agents.registry import load
    run_id = db.insert("runs", objective=inputs.get("objective", ""), status="running", plan=[], state={},
                       completed=[], failed_agent="", error="", started_at=db.now(), finished_at="")
    data = {**inputs, "run_id": run_id}
    planned = execute_agent(load()["Planner"], data, run_id)
    data.update(planned)
    db.execute("UPDATE runs SET plan=?, state=?, completed=? WHERE id=?",
               (json.dumps(planned["plan"]), json.dumps(data), json.dumps([]), run_id))
    return execute_plan(run_id, on_progress)

def resume_run(run_id: int, on_progress=None) -> dict:
    """Continue from the last checkpoint; the injected failure is cleared first."""
    state = json.loads(db.query("SELECT state FROM runs WHERE id=?", (run_id,))[0]["state"])
    state.pop("fail_agent", None)
    db.execute("UPDATE runs SET state=? WHERE id=?", (json.dumps(state), run_id))
    return execute_plan(run_id, on_progress)

def run(ctx: dict) -> OrchestratorOutput:
    row = start_run(ctx)
    return OrchestratorOutput(run_id=row["id"], status=row["status"], completed=json.loads(row["completed"]))

AGENT = AgentSpec("Orchestrator", "Coordinates agents, passes outputs, retries, checkpoints and resumes.",
                  ["LangGraph", "SQLite checkpoints"], ["objective"], OrchestratorOutput, run, order=1)
