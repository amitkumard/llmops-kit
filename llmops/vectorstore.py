"""Vector store operations: versioned indexes behind an alias, tenant filters, real deletes."""
from __future__ import annotations
import time
from .cache import cosine, embed


class VectorStore:
    def __init__(self):
        self.indexes, self.alias = {}, {}

    def build(self, index, docs, embedding_model):
        self.indexes[index] = {"model": embedding_model, "rows": {
            d["id"]: {**d, "vector": embed(d["text"]), "indexed_at": time.time()} for d in docs}}

    def promote(self, alias, index):
        """Point readers at a new index. Returns the old one, which is your rollback."""
        old = self.alias.get(alias)
        self.alias[alias] = index
        return old

    def search(self, alias, query, tenant, k=3, embedding_model=None):
        ix = self.indexes[self.alias[alias]]
        if embedding_model and embedding_model != ix["model"]:
            raise ValueError("query and index use different embedding models")
        q = embed(query)
        rows = [r for r in ix["rows"].values() if r["tenant"] == tenant]   # filter BEFORE ranking
        return sorted(rows, key=lambda r: -cosine(q, r["vector"]))[:k]

    def delete(self, doc_id):
        """Erase from every version, or an old index brings the document back on rollback."""
        return sum(ix["rows"].pop(doc_id, None) is not None for ix in self.indexes.values())


def recall_at_k(results, relevant, k):
    return len(set(results[:k]) & set(relevant)) / len(relevant)
