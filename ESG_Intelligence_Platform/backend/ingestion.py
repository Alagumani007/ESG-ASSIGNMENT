"""Safe upload handling: type, size and content checks before anything is stored."""
import hashlib, re, zipfile
from pathlib import Path
import config
from backend import database as db

ALLOWED = {".pdf", ".docx", ".xlsx", ".csv"}

def validate(name: str, data: bytes) -> str:
    suffix = Path(name).suffix.lower()
    if suffix not in ALLOWED:
        raise ValueError(f"Unsupported file type '{suffix}'. Use PDF, DOCX, XLSX or CSV.")
    if not data:
        raise ValueError("File is empty")
    if len(data) > config.MAX_FILE_MB * 1024 * 1024:
        raise ValueError(f"File is larger than {config.MAX_FILE_MB} MB")
    if suffix == ".pdf" and not data.startswith(b"%PDF"):
        raise ValueError("Not a valid PDF file")
    if suffix in (".docx", ".xlsx") and not data.startswith(b"PK"):
        raise ValueError(f"Not a valid {suffix} file")
    if suffix == ".csv" and b"\x00" in data[:4096]:
        raise ValueError("CSV contains binary data")
    return suffix

def save_upload(name: str, data: bytes, company: str = "", source_type: str = "primary") -> tuple[int, bool]:
    """Store a file once (by content hash). Returns (document_id, is_new)."""
    suffix = validate(name, data)
    if suffix in (".docx", ".xlsx"):
        import io
        with zipfile.ZipFile(io.BytesIO(data)) as archive:      # zip-bomb guard
            if sum(i.file_size for i in archive.infolist()) > 300 * 1024 * 1024:
                raise ValueError("Archive expands to an unsafe size")
    digest = hashlib.sha256(data).hexdigest()
    existing = db.query("SELECT id FROM documents WHERE sha256=?", (digest,))
    if existing:
        return existing[0]["id"], False
    safe_name = re.sub(r"[^\w.\- ]", "_", Path(name).name)[:120]
    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    path = config.UPLOAD_DIR / f"{digest[:16]}{suffix}"
    path.write_bytes(data)
    doc_id = db.insert("documents", name=safe_name, sha256=digest, file_type=suffix[1:], size_bytes=len(data),
                       path=str(path), company=company, source_type=source_type, status="uploaded",
                       error="", warnings=[], uploaded_at=db.now())
    return doc_id, True
