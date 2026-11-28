"""Vector store for resume chunks.

Uses ChromaDB when it is installed; otherwise falls back to an in-memory
NumPy store with the same interface (handy for tests and minimal installs).
"""
import logging
import uuid

import numpy as np

log = logging.getLogger("vectorstore")

try:
    import chromadb
    _client = chromadb.EphemeralClient()
except Exception:  # not installed or failed to start
    chromadb = None
    _client = None


class NumpyStore:
    backend = "numpy"

    def __init__(self):
        self.vecs = np.zeros((0, 1))
        self.docs: list[str] = []
        self.metas: list[dict] = []

    def add(self, embeddings: np.ndarray, documents: list[str], metadatas: list[dict]):
        self.vecs = embeddings
        self.docs = documents
        self.metas = metadatas

    def query(self, embedding: np.ndarray, k: int) -> list[dict]:
        if not self.docs:
            return []
        sims = self.vecs @ embedding
        idx = np.argsort(-sims)[:k]
        return [{"text": self.docs[i], "meta": self.metas[i], "score": float(sims[i])} for i in idx]

    def delete(self):
        pass


class ChromaStore:
    backend = "chromadb"

    def __init__(self):
        name = f"resume_{uuid.uuid4().hex[:12]}"
        try:
            self.col = _client.create_collection(name=name, configuration={"hnsw": {"space": "cosine"}})
        except Exception:  # older chromadb versions
            self.col = _client.create_collection(name=name, metadata={"hnsw:space": "cosine"})
        self.name = name

    def add(self, embeddings: np.ndarray, documents: list[str], metadatas: list[dict]):
        self.col.add(
            ids=[str(i) for i in range(len(documents))],
            embeddings=embeddings.tolist(),
            documents=documents,
            metadatas=metadatas,
        )

    def query(self, embedding: np.ndarray, k: int) -> list[dict]:
        n = self.col.count()
        if not n:
            return []
        r = self.col.query(query_embeddings=[embedding.tolist()], n_results=min(k, n))
        return [
            {"text": d, "meta": m, "score": 1.0 - float(dist)}  # cosine distance -> similarity
            for d, m, dist in zip(r["documents"][0], r["metadatas"][0], r["distances"][0])
        ]

    def delete(self):
        try:
            _client.delete_collection(self.name)
        except Exception:
            pass


def new_store():
    if _client is not None:
        try:
            return ChromaStore()
        except Exception as e:
            log.warning("ChromaDB unavailable (%s); using NumPy store", e)
    return NumpyStore()
