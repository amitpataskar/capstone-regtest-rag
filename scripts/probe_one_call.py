"""Diagnostic probe: ONE writer-agent call (functional requirements) with real blended context.
Purpose: isolate why full pipeline runs die at the LLM phase. Bounded output for foreground runs.
Usage: python -u scripts/probe_one_call.py [--max-tokens 1200]
"""
import sys, time, json, argparse
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from src.regtest_rag.config import load_settings
from src.regtest_rag.indexing import Embedder, VectorStore
from src.regtest_rag.retrieval import Reranker, TwoStageRetriever
from src.regtest_rag.generation import LLM
from src.regtest_rag import agents

SCOPE = "Originator profile migration and validation"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-tokens", type=int, default=1200)
    args = ap.parse_args()

    cfg = load_settings()
    t0 = time.time()

    emb = Embedder(cfg["embedding"]["model"], cfg["embedding"]["device"])
    store = VectorStore(cfg["paths"]["chroma_dir"], emb)
    rr = Reranker(cfg["reranker"]["model"], cfg["reranker"]["device"])
    retr = TwoStageRetriever(store, rr, cfg["retrieval"]["top_k"], cfg["retrieval"]["rerank_top_n"])

    ctx = []
    for track, n in (("techno-functional", 4), ("regulatory", 2)):
        ctx.extend(retr.retrieve(SCOPE, track=track)[:n])
    print(f"[{time.time()-t0:6.1f}s] context ready: {len(ctx)} chunks", flush=True)

    llm = LLM(cfg["llm"])
    print(f"[{time.time()-t0:6.1f}s] loading LLM + first call (max_tokens={args.max_tokens})...", flush=True)

    ts = time.time()
    # single bounded call through the full agent path
    from src.regtest_rag import prompts
    env = llm.complete_envelope(
        prompts.SYSTEM,
        prompts.FUNCTIONAL_REQ_PROMPT.format(scope=SCOPE, context=agents.context_block(ctx)),
        max_tokens=args.max_tokens, retries=0)
    dt = time.time() - ts
    print(f"[{time.time()-t0:6.1f}s] LLM call finished in {dt:.0f}s", flush=True)

    from src.regtest_rag.schemas import FunctionalRequirement
    from src.regtest_rag.agents import _validate
    res = _validate(env, FunctionalRequirement, ctx, "FR", epic=SCOPE, track="functional")
    print(f"kept={len(res.items)} dropped={res.dropped} gaps={len(res.gaps)} "
          f"parse_failure={res.parse_failure}", flush=True)
    for g in res.gaps:
        print(f"  GAP({g.get('kind','?')}): {str(g.get('issue',''))[:140]}", flush=True)
    for it in res.items:
        print(f"  {it.id}: {it.title[:80]} (cites: {[c.source for c in it.citations]})", flush=True)

    out = REPO / "data" / "outputs" / "probe_one_call.json"
    out.write_text(json.dumps({"envelope": env, "kept": len(res.items),
                               "dropped": res.dropped, "call_seconds": round(dt, 1)},
                              indent=2, default=str), encoding="utf-8")
    print(f"saved: {out}", flush=True)


if __name__ == "__main__":
    main()
