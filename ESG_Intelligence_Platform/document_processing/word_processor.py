"""DOCX paragraphs (grouped by heading) and tables."""
from docx import Document
from document_processing.common import table_block, text_block

def process(path: str) -> tuple[list, list]:
    document = Document(path)
    blocks, section, lines = [], "start", []
    def flush():
        if lines:
            blocks.append(text_block(f"section '{section}'", "\n".join(lines)))
            lines.clear()
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if not text:
            continue
        if paragraph.style.name.startswith("Heading"):
            flush()
            section = text
        lines.append(text)
    flush()
    for index, table in enumerate(document.tables, start=1):
        rows = [(f"row {i}", [c.text.strip() for c in row.cells]) for i, row in enumerate(table.rows, start=1)]
        blocks.append(table_block(f"table {index}", rows))
    return blocks, []
