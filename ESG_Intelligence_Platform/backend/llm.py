"""Optional LLM through any OpenAI-compatible API. Every call is logged with tokens, latency and cost."""
import logging, time
import requests
import config
from backend import database as db

log = logging.getLogger("llm")

def available() -> bool:
    return bool(config.LLM_API_KEY)

def chat(system: str, user: str, run_id: int | None = None, agent: str = "") -> str | None:
    """Return the model reply, or None so callers use their labelled rule-based fallback."""
    if not available():
        return None
    used = db.query("SELECT COUNT(*) n FROM llm_calls WHERE run_id=?", (run_id,))[0]["n"]
    if run_id and used >= config.LLM_MAX_CALLS_PER_RUN:
        return None
    start, error, reply, usage, retries = time.time(), "", None, {}, 0
    for attempt in range(2):
        retries = attempt
        try:
            response = requests.post(
                f"{config.LLM_BASE_URL.rstrip('/')}/chat/completions", timeout=40,
                headers={"Authorization": f"Bearer {config.LLM_API_KEY}"},
                json={"model": config.LLM_MODEL, "temperature": 0,
                      "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
            response.raise_for_status()
            body = response.json()
            reply, usage, error = body["choices"][0]["message"]["content"].strip(), body.get("usage", {}), ""
            break
        except Exception as exc:
            error = f"{type(exc).__name__}: {str(exc)[:200]}"
            log.warning("LLM call failed: %s", error)
            time.sleep(2)
    p_in, p_out = usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
    db.insert("llm_calls", run_id=run_id, agent=agent, model=config.LLM_MODEL, prompt_tokens=p_in,
              completion_tokens=p_out, latency_ms=round((time.time() - start) * 1000, 1),
              cost_usd=(p_in * config.LLM_PRICE_IN + p_out * config.LLM_PRICE_OUT) / 1e6,
              retries=retries, error=error, created_at=db.now())
    return reply
