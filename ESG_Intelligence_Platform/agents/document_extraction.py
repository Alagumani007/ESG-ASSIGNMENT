"""Agent 6: reads PDF, DOCX, XLSX and CSV files into located text, tables and metrics."""
from pathlib import Path
from pydantic import BaseModel
from agents.base import AgentSpec
from backend import database as db
from document_processing import excel_processor, pdf_processor, word_processor
from document_processing.metric_extractor import extract, find_facility, find_year
from document_processing.text_chunker import chunk

PROCESSORS = {"pdf": pdf_processor.process, "docx": word_processor.process,
              "xlsx": excel_processor.process_xlsx, "csv": excel_processor.process_csv}

class ExtractionOutput(BaseModel):
    processed: int
    failed: list[str]
    facts: int
    chunks: int

def extract_document(doc: dict) -> tuple[int, int]:
    blocks, warnings = PROCESSORS[doc["file_type"]](doc["path"])
    if not blocks:
        raise ValueError("No readable content found. " + "; ".join(warnings[:3]))
    head = " ".join(b["text"][:600] for b in blocks[:2])
    default_year = find_year(Path(doc["name"]).stem.replace("_", " ")) or find_year(head)
    facts = extract(blocks, default_year)
    db.execute("DELETE FROM chunks WHERE doc_id=?", (doc["id"],))
    db.execute("DELETE FROM facts WHERE doc_id=?", (doc["id"],))
    chunk_count = 0
    for block in blocks:
        for piece in chunk(block["text"]):
            db.insert("chunks", doc_id=doc["id"], location=block["location"], text=piece,
                      year=find_year(piece), facility=find_facility(piece), category="")
            chunk_count += 1
    for fact in facts:
        db.insert("facts", doc_id=doc["id"], **fact)
    db.execute("UPDATE documents SET status='extracted', error='', warnings=? WHERE id=?",
               (str(warnings[:20]), doc["id"]))
    return len(facts), chunk_count

def run(ctx: dict) -> ExtractionOutput:
    done, failed, facts, chunks = 0, [], 0, 0
    for doc in db.query("SELECT * FROM documents WHERE status!='extracted'"):
        try:
            f, c = extract_document(doc)
            done, facts, chunks = done + 1, facts + f, chunks + c
        except Exception as error:                       # one bad file must not stop the others
            message = f"{type(error).__name__}: {error}"
            db.execute("UPDATE documents SET status='failed', error=? WHERE id=?", (message, doc["id"]))
            failed.append(f"{doc['name']}: {message}")
    return ExtractionOutput(processed=done, failed=failed, facts=facts, chunks=chunks)

AGENT = AgentSpec("Document Extraction", "Extracts text, tables and metrics with page or cell references.",
                  ["PyMuPDF", "python-docx", "openpyxl", "csv", "Tesseract OCR (optional)"], [], ExtractionOutput, run, order=6)
