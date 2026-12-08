"""In-memory vector index rebuilt from the SQLite chunk table (chunks are the persistent store)."""
from backend import database as db
from rag.embeddings import LsaEmbedder

class VectorStore:
    def __init__(self):
        self.chunks = db.query("""SELECT c.*, d.name AS document, d.company, d.source_type
                                  FROM chunks c JOIN documents d ON d.id = c.doc_id""")
        self.embedder = LsaEmbedder([c["text"] for c in self.chunks]) if self.chunks else None

    def similarities(self, query: str):
        return self.embedder.vectors @ self.embedder.embed(query)
