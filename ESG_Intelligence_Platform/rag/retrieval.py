"""Hybrid retrieval: semantic (LSA) + keyword (BM25), filters, duplicate detection."""
import math, re
from collections import Counter
from rag.vector_store import VectorStore

STOP = set("a an the of in on for to and or is are was were what which how much many does do did our your company "
           "organisation organization please provide state report reported total during with by at from have has "
           "it its this that be as any there".split())
SYNONYMS = {"power": "electricity", "female": "women", "gender": "women", "bribery": "corruption",
            "staff": "employees", "workforce": "employees", "emission": "emissions", "ghg": "emissions",
            "accidents": "injury", "injuries": "injury"}

def tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [SYNONYMS.get(w, w) for w in words if w not in STOP and len(w) > 1]

class HybridRetriever:
    def __init__(self):
        self.store = VectorStore()
        self.docs = [Counter(tokens(c["text"])) for c in self.store.chunks]
        self.lengths = [sum(d.values()) for d in self.docs]
        self.average = sum(self.lengths) / len(self.lengths) if self.lengths else 1
        self.frequency = Counter(t for d in self.docs for t in d)

    def bm25(self, terms: list[str], index: int, k1=1.5, b=0.75) -> float:
        score, total = 0.0, len(self.docs)
        for term in terms:
            tf = self.docs[index].get(term, 0)
            if tf:
                idf = math.log(1 + (total - self.frequency[term] + 0.5) / (self.frequency[term] + 0.5))
                score += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * self.lengths[index] / (self.average or 1)))
        return score

    def search(self, query: str, top_k=4, year=None, facility=None, company=None) -> list[dict]:
        if not self.store.chunks:
            return []
        terms = list(dict.fromkeys(tokens(query)))
        semantic = self.store.similarities(" ".join(terms) or query)
        keyword = [self.bm25(terms, i) for i in range(len(self.docs))]
        top_keyword = max(keyword) or 1
        results = []
        for i, chunk in enumerate(self.store.chunks):
            if year and chunk["year"] and chunk["year"] != year:
                continue
            if facility and chunk["facility"] and chunk["facility"].lower() != facility.lower():
                continue
            if company and chunk["company"] and chunk["company"].lower() != company.lower():
                continue
            coverage = len([t for t in terms if t in self.docs[i]]) / (len(terms) or 1)
            score = 0.5 * keyword[i] / top_keyword + 0.5 * max(float(semantic[i]), 0)
            if chunk["source_type"] != "primary":
                score *= 0.8
            results.append({**chunk, "score": round(score, 3), "coverage": round(coverage, 2), "duplicate_of": None})
        results.sort(key=lambda r: (-r["score"], r["source_type"] != "primary"))
        unique = []
        for result in results:                      # near-identical text is not independent confirmation
            words = set(tokens(result["text"]))
            twin = next((u for u in unique if len(words & u["_w"]) / (len(words | u["_w"]) or 1) > 0.85), None)
            if twin:
                twin.setdefault("duplicates", []).append(f"{result['document']} ({result['location']})")
                continue
            result["_w"] = words
            unique.append(result)
            if len(unique) == top_k:
                break
        for item in unique:
            item.pop("_w")
        return unique
