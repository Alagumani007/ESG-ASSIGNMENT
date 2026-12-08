"""Local embeddings: TF-IDF + truncated SVD (LSA). No API key or model download needed."""
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

class LsaEmbedder:
    def __init__(self, texts: list[str]):
        self.vectorizer = TfidfVectorizer(ngram_range=(1, 2), stop_words="english", sublinear_tf=True)
        matrix = self.vectorizer.fit_transform(texts)
        size = min(128, matrix.shape[0] - 1, matrix.shape[1] - 1)
        self.svd = TruncatedSVD(n_components=size, random_state=7) if size >= 2 else None
        self.vectors = normalize(self.svd.fit_transform(matrix) if self.svd else matrix.toarray())

    def embed(self, text: str):
        row = self.vectorizer.transform([text])
        return normalize(self.svd.transform(row) if self.svd else row.toarray())[0]
