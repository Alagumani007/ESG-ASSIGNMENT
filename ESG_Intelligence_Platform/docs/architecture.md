# Architecture

```mermaid
flowchart TD
  U[User] --> UI[Streamlit dashboard]
  API[FastAPI] --> O
  UI --> O[1 Orchestrator - LangGraph]
  O --> P[2 Planner]
  P --> DE[6 Document Extraction] --> M[7 ESG Mapping]
  M -->|web requested| R[3 Research] --> WS[4 Web Search] --> SC[5 Web Scraping] --> RAG
  M --> RAG[8 RAG: LSA + BM25]
  RAG --> C[9 Calculation] --> CO[10 Compliance] --> V[11 Verification] --> RG[12 Report PDF/Excel]
  O <--> DB[(SQLite: evidence, checkpoints, logs, approvals)]
  V --> H[Human review: conflicts and approvals] --> DB
  RAG -. optional .-> LLM[OpenAI-compatible LLM]
```
