"""Agent 4: finds public sources. Tavily if a key is set, otherwise the Wikipedia search API."""
import re
import requests
from pydantic import BaseModel
from agents.base import AgentSpec
from backend import database as db
import config

HEADERS = {"User-Agent": "ESG-Intelligence-Platform/1.0 (student project)"}

class SearchOutput(BaseModel):
    provider: str
    results: list[dict]
    errors: list[str]

def search(query: str) -> list[dict]:
    if config.TAVILY_API_KEY:
        response = requests.post("https://api.tavily.com/search", timeout=20,
                                 headers={"Authorization": f"Bearer {config.TAVILY_API_KEY}"},
                                 json={"query": query, "max_results": 3})
        response.raise_for_status()
        return [{"url": r["url"], "title": r["title"]} for r in response.json()["results"]]
    response = requests.get("https://en.wikipedia.org/w/api.php", headers=HEADERS, timeout=15,
                            params={"action": "query", "list": "search", "srsearch": query, "format": "json", "srlimit": 2})
    response.raise_for_status()
    return [{"url": "https://en.wikipedia.org/wiki/" + re.sub(" ", "_", r["title"]), "title": r["title"]}
            for r in response.json()["query"]["search"]]

def run(ctx: dict) -> SearchOutput:
    provider = "Tavily" if config.TAVILY_API_KEY else "Wikipedia API (fallback, secondary source)"
    results, errors, seen = [], [], set()
    for query in ctx.get("queries", [])[:3]:
        try:
            for item in search(query):
                if item["url"] not in seen:
                    seen.add(item["url"])
                    results.append({**item, "query": query, "retrieved_at": db.now()})
        except Exception as error:
            errors.append(f"{query}: {type(error).__name__}")
    return SearchOutput(provider=provider, results=results, errors=errors)

AGENT = AgentSpec("Web Search", "Searches public sources and records URLs with retrieval times.",
                  ["Tavily API", "Wikipedia API"], ["queries"], SearchOutput, run, order=4)
