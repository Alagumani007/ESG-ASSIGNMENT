# ESG Sustainability Intelligence Platform

A 12-agent system that reads sustainability documents, extracts ESG metrics, auto-fills questionnaires with page or cell references, calculates emissions, screens disclosures, flags conflicts and produces PDF/Excel reports. Built for the Impactree.ai assignment.

## Tech stack
Python 3.12, Streamlit + Plotly (UI), FastAPI (API), LangGraph (orchestration), Pydantic (agent output schemas), SQLite, scikit-learn LSA embeddings + BM25 (retrieval), PyMuPDF, python-docx, openpyxl, ReportLab.

Why LSA instead of ChromaDB/FAISS: no model download or native index, so it installs easily on Windows. Chunks persist in SQLite and the index is rebuilt in memory.

Architecture: [docs/architecture.md](docs/architecture.md). Schema: [docs/database_schema.md](docs/database_schema.md).

## Run locally (Windows PowerShell)
```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m streamlit run app.py
```
Open http://localhost:8501. API (optional): `.venv\Scripts\python -m uvicorn backend.main:app --reload`, docs at http://localhost:8000/docs. The API has no authentication, so keep it local.

Environment variables: copy `.env.example` to `.env`. All are optional (LLM_API_KEY, LLM_BASE_URL, LLM_MODEL, LLM_PRICE_IN_PER_M, LLM_PRICE_OUT_PER_M, LLM_MAX_CALLS_PER_RUN, TAVILY_API_KEY, APP_PASSWORD, MAX_FILE_MB, ESG_DB_PATH).

Without an LLM key, planning, extraction and questionnaire answers are rule-based or extractive, and the UI says so. With a key, the LLM only rewrites free-text answers from retrieved evidence. It never does arithmetic.

## Agents
| Agent | Role |
|---|---|
| Orchestrator | LangGraph execution, retries, checkpoints, resume |
| Planner | Chooses the steps (rule-based) |
| Research | Finds gaps, writes queries |
| Web Search | Tavily, or Wikipedia API fallback |
| Web Scraping | robots.txt, rate limit, rel=next pagination |
| Document Extraction | PDF, DOCX, XLSX, CSV, optional OCR |
| ESG Mapping | E/S/G classes, question to metric |
| RAG | Hybrid retrieval and grounded answers |
| Calculation | Scope 1, 2, 3 (waste), intensity |
| Compliance | Missing vs potential non-compliance |
| Verification | Evidence tracing and conflicts |
| Report Generation | PDF and Excel |

## Tests and scores
```powershell
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m evaluation.evaluate
.venv\Scripts\python -m evaluation.holdout
```
Dataset: `data/sample_documents` is **synthetic** (a fictional company), created by `data/make_samples.py`. Ground truth: `data/ground_truth.json`.

| Measure | Result |
|---|---|
| Extraction recall / precision (synthetic set) | 100% / 100% |
| Questionnaire auto-fill accuracy (20 questions) | 100% |
| Evidence coverage (share of questions with evidence; 5 are deliberately unanswerable) | 75% |
| Validation pass rate (answered questions; the conflict correctly fails) | 93.3% |
| Calculation correctness (5 cases) | 100% |
| Extraction on 15 held-out, differently worded sentences | **67% (10/15)** |
| Stress test | 1,000 questions in under 1 s on the development machine (repeats of 20 questions, 4 small documents, LLM off) |

The 100% figures are on data the rules were developed against, so they overstate real-world accuracy. The held-out figure is a better guide. It is also small.

## Known limitations
- Rule-based extraction can miss unusual wording and can pick the wrong number in sentences such as "improved from X to Y". Review values before use.
- Complex or multi-column tables in real annual reports may not extract correctly.
- OCR needs Tesseract installed (included in the Docker image; locally also `pip install pytesseract pillow`).
- JavaScript-rendered web pages are not supported.
- Only simple SUM formulas are evaluated when a workbook has no saved results.
- Conflicts are matched on metric, year and facility. Organisational boundary differences are not detected automatically.
- Framework mappings are a simplified subset, not legal assurance.
- Emission factors were taken or checked through third-party pages that cite CEA and DEFRA/DESNZ (links in `config/emission_factors.json`). Verify against the official files. UK fuel and waste factors are proxies for India.
- Single shared workspace: no user accounts. Use APP_PASSWORD on public deployments.

## Deployment (Render, Docker)
1. Push this repository to GitHub.
2. On render.com: New > Web Service > connect the repository. Render detects the Dockerfile.
3. Add the environment variable APP_PASSWORD if you want it protected, and share the password with reviewers.
4. Deploy, then open the URL. Storage on a free instance is temporary, so data resets on restart.

## Upload to GitHub
```powershell
git init
git add .
git commit -m "ESG Sustainability Intelligence Platform"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO.git
git push -u origin main
```
