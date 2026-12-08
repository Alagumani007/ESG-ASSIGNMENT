"""PDF text and tables with page numbers. Scanned pages use OCR if Tesseract is installed."""
import io
import pymupdf
from document_processing.common import table_block, text_block

def ocr_page(page) -> str:
    import pytesseract            # optional dependency
    from PIL import Image
    pixmap = page.get_pixmap(dpi=200)
    return pytesseract.image_to_string(Image.open(io.BytesIO(pixmap.tobytes("png"))))

def process(path: str) -> tuple[list, list]:
    blocks, warnings = [], []
    with pymupdf.open(path) as pdf:
        if pdf.needs_pass:
            raise ValueError("PDF is password protected")
        for number, page in enumerate(pdf, start=1):
            tables = list(page.find_tables().tables)
            boxes = [pymupdf.Rect(t.bbox) for t in tables]
            # keep text outside tables so table values are not counted twice
            parts = [b[4] for b in page.get_text("blocks")
                     if b[6] == 0 and not any(box.intersects(pymupdf.Rect(b[:4])) for box in boxes)]
            text = "\n".join(parts).strip()
            if not text and not tables:
                try:
                    text = ocr_page(page).strip()
                    warnings.append(f"Page {number}: text read by OCR")
                except Exception as error:
                    warnings.append(f"Page {number}: scanned page, OCR unavailable ({type(error).__name__})")
            if text:
                blocks.append(text_block(f"page {number}", text))
            for index, table in enumerate(tables, start=1):
                rows = [(f"row {i}", cells) for i, cells in enumerate(table.extract(), start=1)]
                blocks.append(table_block(f"page {number}, table {index}", rows))
    return blocks, warnings
