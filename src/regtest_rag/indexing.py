"""
Indexing stage: embed chunks into dense vectors and store them for similarity search.
Handles index refresh (embedding rot) via per-document content hashing in build_index.py.
"""
from __future__ import annotations
from typing import List
from .schemas import SourceChunk, RetrievedChunk


class Embedder:
    """Wraps a sentence-transformers BI-ENCODER (BAAI/bge-small-en-v1.5).

    A bi-encoder maps each text independently to a fixed-length vector. We L2-normalise the
    vectors so that a dot product equals cosine similarity -- texts that mean similar things
    end up close together in vector space."""
    def __init__(self, model: str, device: str = "cpu"):
        from sentence_transformers import SentenceTransformer
        self.model_name = model
        self.model = SentenceTransformer(model, device=device)

    def encode(self, texts: List[str], batch_size: int = 64, show: bool = False):
        return self.model.encode(texts, batch_size=batch_size,
                                 normalize_embeddings=True, show_progress_bar=show).tolist()


class VectorStore:
    """Chroma persistent collection using cosine space (an approximate-nearest-neighbour index)."""
    def __init__(self, chroma_dir: str, embedder: Embedder, collection: str = "regtest"):
        import chromadb
        self.embedder = embedder
        self.client = chromadb.PersistentClient(path=chroma_dir)
        self.collection = self.client.get_or_create_collection(
            name=collection, metadata={"hnsw:space": "cosine"})

    def count(self) -> int:
        return self.collection.count()

    def delete_doc(self, doc_path: str) -> None:
        """Remove all chunks belonging to one document (used before re-indexing a changed doc)."""
        self.collection.delete(where={"doc_path": doc_path})

    def upsert(self, chunks: List[SourceChunk], batch_size: int = 64, show: bool = False) -> int:
        """Embed and store chunks. Deterministic chunk_ids make this idempotent
        (re-running updates in place instead of duplicating)."""
        if not chunks:
            return 0
        embeddings = self.embedder.encode([c.text for c in chunks], batch_size=batch_size, show=show)
        self.collection.upsert(
            ids=[c.chunk_id for c in chunks],
            embeddings=embeddings,
            documents=[c.text for c in chunks],
            metadatas=[{"source": c.source, "track": c.track, "doc_path": c.doc_path,
                        "section": c.metadata.get("section", "")} for c in chunks],
        )
        return len(chunks)

    def get_chunks(self, chunk_ids: List[str]) -> List[SourceChunk]:
        """Fetch chunks by exact id (citation verification: does the cited chunk exist,
        and does the quoted text actually appear in it?)."""
        chunk_ids = list(dict.fromkeys(chunk_ids))   # an artifact may cite one chunk twice
        if not chunk_ids:
            return []
        res = self.collection.get(ids=chunk_ids, include=["documents", "metadatas"])
        return [SourceChunk(chunk_id=cid, source=meta.get("source", ""),
                            track=meta.get("track", ""), doc_path=meta.get("doc_path", ""),
                            text=doc, metadata={"section": meta.get("section", "")})
                for cid, doc, meta in zip(res["ids"], res["documents"], res["metadatas"])]

    def query(self, text: str, top_k: int, track: str | None = None) -> List[RetrievedChunk]:
        """Stage-1 retrieval: embed the query and fetch the top_k nearest chunks by cosine.
        `track` optionally restricts recall to one grounding layer ("regulatory" |
        "techno-functional") — the dual-grounding router uses this so a 12-doc layer is never
        drowned by a 3,000-chunk layer."""
        q = self.embedder.encode([text])[0]
        res = self.collection.query(query_embeddings=[q], n_results=top_k,
                                    where={"track": track} if track else None,
                                    include=["documents", "metadatas", "distances"])
        out: List[RetrievedChunk] = []
        for cid, doc, meta, dist in zip(res["ids"][0], res["documents"][0],
                                        res["metadatas"][0], res["distances"][0]):
            chunk = SourceChunk(chunk_id=cid, source=meta.get("source", ""),
                                track=meta.get("track", ""), doc_path=meta.get("doc_path", ""),
                                text=doc, metadata={"section": meta.get("section", "")})
            # cosine distance -> similarity score in [0,1] (higher = closer)
            out.append(RetrievedChunk(chunk=chunk, vector_score=1.0 - float(dist)))
        return out
