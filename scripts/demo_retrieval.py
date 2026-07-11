"""CLI: demonstrate AND measure two-stage retrieval (reranker uplift = headline metric #1).

Runs a small labelled query set, retrieves with the vector-only baseline and with the
cross-encoder reranker, and reports Mean Reciprocal Rank (MRR) for each + the uplift.

Usage: python scripts/demo_retrieval.py
Writes: data/outputs/retrieval_demo.md
"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from src.regtest_rag.config import load_settings
from src.regtest_rag.indexing import Embedder, VectorStore
from src.regtest_rag.retrieval import Reranker, TwoStageRetriever

# Labelled queries: gold = a substring expected in the most relevant source label / doc path.
# track = optional dual-grounding routing (None = search both layers).
# v2 set (2026-06-28): original 8 kept for comparability + harder paraphrase queries (little/no
# keyword overlap with the gold doc) where reranker precision has headroom to show.
QUERIES = [
    # -- original 8 (v1) --
    ("What are the Same-Day ACH submission deadlines and settlement times?", "same_day_settlement", None),
    ("When must an originator act on a Notification of Change (NOC)?", "returns_noc_spec", None),
    ("What is the consumer error resolution timing under Regulation E?", "1005", None),
    ("What is the default daily limit configured for an originator?", "originator_profile_spec", None),
    ("How is a return with code R10 handled?", "returns_noc_spec", None),
    ("Which SEC codes are authorised by default for an originator?", "originator_profile_spec", None),
    ("What funds availability rules apply to deposited checks?", "229", None),
    ("How does CCB settlement posting change at cutover?", "same_day_settlement", None),
    # -- v2 additions: paraphrases with low keyword overlap (stress semantic matching) --
    ("A receiving bank tells us the account number on file is wrong - how long do we have to fix our records?", "returns_noc_spec", None),
    ("A customer says a debit on their statement was never approved - what must the bank do and by when?", "1005", None),
    ("Can a payroll batch be submitted in the afternoon and still pay out today?", "same_day_settlement", None),
    ("What must be set up before a new company can start sending ACH files?", "originator_profile_spec", None),
    ("Why might a perfectly valid file be blocked because the company sent too much money this week?", "limits_exposure_spec", None),
    # -- v2 additions: dual-grounding routing (same NOC question, recall restricted per layer) --
    ("When must an originator act on a Notification of Change (NOC)?", "returns_noc_spec", "techno-functional"),
    ("What are the error resolution obligations for electronic fund transfers?", "1005", "regulatory"),
]


def rank_of_gold(hits, gold: str) -> int:
    for i, h in enumerate(hits, 1):
        hay = (h.chunk.source + " " + h.chunk.doc_path).lower()
        if gold.lower() in hay:
            return i
    return 0


def mrr(rank: int) -> float:
    return 1.0 / rank if rank else 0.0


def main():
    cfg = load_settings()
    emb = Embedder(cfg["embedding"]["model"], cfg["embedding"]["device"])
    store = VectorStore(cfg["paths"]["chroma_dir"], emb)
    rr = Reranker(cfg["reranker"]["model"], cfg["reranker"]["device"])
    retr = TwoStageRetriever(store, rr, cfg["retrieval"]["top_k"], cfg["retrieval"]["rerank_top_n"])

    rows, base_sum, rer_sum = [], 0.0, 0.0
    for q, gold, track in QUERIES:
        reranked, baseline = retr.retrieve(q, with_baseline=True, track=track)
        rb, rg = rank_of_gold(baseline, gold), rank_of_gold(reranked, gold)
        base_sum += mrr(rb); rer_sum += mrr(rg)
        rows.append((q, gold, track or "both", rb, rg,
                     reranked[0].chunk.source if reranked else "-"))

    n = len(QUERIES)
    base_mrr, rer_mrr = base_sum / n, rer_sum / n
    uplift_pct = (rer_mrr / base_mrr - 1) * 100 if base_mrr else 0.0

    lines = [
        "# Retrieval Demo - Reranker Uplift (headline metric #1)", "",
        f"Queries: {n} | top_k={cfg['retrieval']['top_k']} -> rerank_top_n={cfg['retrieval']['rerank_top_n']}",
        f"Embedding: {cfg['embedding']['model']} | Reranker: {cfg['reranker']['model']}", "",
        "| Query | Gold | Track | Vector rank | Reranked rank | Top reranked source |",
        "|---|---|---|---:|---:|---|",
    ]
    for q, gold, track, rb, rg, src in rows:
        lines.append(f"| {q} | {gold} | {track} | {rb or '-'} | {rg or '-'} | {src} |")
    lines += [
        "",
        f"**MRR vector-only (baseline): {base_mrr:.3f}**",
        f"**MRR with cross-encoder rerank: {rer_mrr:.3f}**",
        f"**Reranker uplift: {rer_mrr - base_mrr:+.3f} ({uplift_pct:+.0f}%)**",
        "", "_rank 1 = gold source retrieved first; '-' = not in top-n_",
    ]
    out = REPO / "data" / "outputs" / "retrieval_demo.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print("\nsaved:", out)


if __name__ == "__main__":
    main()
