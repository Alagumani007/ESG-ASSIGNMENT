# Demo video script (about 5 minutes)

Reset first: Settings > tick the box > Reset database.

1. **Intro (20 s)** "This is a multi-agent ESG platform. Every answer links back to its evidence."
2. **Upload (45 s)** Document Management: upload the 4 files from data/sample_documents (say they are synthetic test data). Then upload one real public sustainability/BRSR report. Show page references in the preview.
3. **Questionnaire (45 s)** Questionnaire: upload data/sample_documents/questionnaire.xlsx. Point out the unusual column name "Buyer's query".
4. **Failure and recovery (60 s)** AI Agents: set "force one agent to fail" to **Calculation**, Run workflow. Show the red failure and 2 attempts. Click **Resume failed run**: earlier agents are not repeated.
5. **Monitoring (45 s)** Show the 12-agent status table, timeline, LLM usage and agent registry.
6. **Auto-fill and evidence (45 s)** Questionnaire results, then Evidence Explorer: source, page, lineage. Approve one answer.
7. **Conflict (45 s)** ESG Analysis: water is 38,200 kL in the report and 41,500 kL estimated in the CSV. Show it was not silently picked. Record a decision, then run the workflow again.
8. **Calculations (30 s)** Carbon Calculator: formula and factor source.
9. **Compliance and report (30 s)** Missing disclosure vs potential non-compliance, then download the PDF.
10. **Scores (20 s)** Settings > Run evaluation. State that the test data is synthetic and the held-out sentence score is lower.
