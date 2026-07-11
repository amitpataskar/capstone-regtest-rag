"""
Retrieval stage: TWO-STAGE retrieval = bi-encoder recall -> cross-encoder rerank.

Stage 1 (bi-encoder, in indexing.VectorStore.query) is fast but approximate: it compares
pre-computed vectors, so it can surface "related-but-wrong" chunks.
Stage 2 (cross-encoder reranker) reads each (query, passage) pair TOGETHER and outputs a
relevance score. It is slower but far more precise -- so we recall many (top_k) cheaply,
then rerank to keep only the best (rerank_top_n). The reranker is MANDATORY by design;
it is the single biggest lever against retrieval-driven hallucination.
"""
from __future__ import annotations
from typing import List
from .schemas import RetrievedChunk
from .indexing import VectorStore


class Reranker:
    """Wraps a sentence-transformers CROSS-ENCODER (BAAI/bge-reranker-base)."""
    def __init__(self, model: str, device: str = "cpu"):
        from sentence_transformers import CrossEncoder
        self.model_name = model
        self.model = CrossEncoder(model, device=device)

    def score(self, query: str, passages: List[str]) -> List[float]:
        if not passages:
            return []
        return [float(s) for s in self.model.predict([(query, p) for p in passages])]


class TwoStageRetriever:
    def __init__(self, store: VectorStore, reranker: Reranker, top_k: int, rerank_top_n: int):
        self.store = store
        self.reranker = reranker
        self.top_k = top_k
        self.rerank_top_n = rerank_top_n

    def retrieve(self, query: str, with_baseline: bool = False, track: str | None = None):
        """Return the reranked top-n chunks. If with_baseline=True, also return the
        vector-only top-n so callers can MEASURE the reranker's uplift. `track` routes
        recall to one grounding layer (dual-grounding router)."""
        hits = self.store.query(query, self.top_k, track=track)         # stage 1: fast recall
        scores = self.reranker.score(query, [h.chunk.text for h in hits])  # stage 2: precise rerank
        for h, s in zip(hits, scores):
            h.rerank_score = s
        reranked = sorted(
            hits, key=lambda h: (h.rerank_score if h.rerank_score is not None else -1e9),
            reverse=True)[:self.rerank_top_n]
        if with_baseline:
            baseline = hits[:self.rerank_top_n]                         # vector-only top-n
            return reranked, baseline
        return reranked
