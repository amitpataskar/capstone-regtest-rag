"""CLI: EPIC discovery — derive testable scopes FROM the engagement repository.

Makes the repository itself the pipeline's entry point: sample one representative
passage per engagement document, ask the model to derive 4-8 testable EPICs (each
citation-gated like every other artifact), persist them for the GUI/CLI to run.

Reads chunks straight from the Chroma index (no embedding needed for a lookup),
so the only heavy load is the single LLM call.

Usage:  python -u scripts/discover_epics.py            [--track techno-functional]
Output: data/outputs/epics_engagement.json
"""
import sys, json, time, argparse
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from src.regtest_rag.config import load_settings
from src.regtest_rag.generation import LLM
from src.regtest_rag.schemas import SourceChunk, RetrievedChunk
from src.regtest_rag import agents

SNIPPET_CHARS = 700     # per-doc excerpt; 12 docs x 700 chars fits n_ctx comfortably


def sample_per_doc(chroma_dir: str, track: str):
    """One representative chunk per document of the given layer, straight from Chroma."""
    import chromadb
    col = chromadb.PersistentClient(path=chroma_dir).get_or_create_collection("regtest")
    res = col.get(where={"track": track}, include=["documents", "metadatas"])
    by_doc = {}
    for cid, doc, meta in zip(res["ids"], res["documents"], res["metadatas"]):
        path = meta.get("doc_path", "")
        # keep the longest chunk per document as its most representative excerpt
        if path not in by_doc or len(doc) > len(by_doc[path][1]):
            by_doc[path] = (cid, doc, meta)
    out = []
    for path in sorted(by_doc):
        cid, doc, meta = by_doc[path]
        out.append(RetrievedChunk(chunk=SourceChunk(
            chunk_id=cid, source=meta.get("source", ""), track=meta.get("track", ""),
            doc_path=path, text=doc[:SNIPPET_CHARS]), vector_score=1.0))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", default="techno-functional",
                    help="grounding layer to discover EPICs from")
    args = ap.parse_args()

    cfg = load_settings()
    t0 = time.time()
    sampled = sample_per_doc(cfg["paths"]["chroma_dir"], args.track)
    if not sampled:
        print(f"No indexed chunks for track '{args.track}' - build the index first.")
        sys.exit(1)
    print(f"[{time.time()-t0:5.1f}s] sampled {len(sampled)} documents; deriving EPICs...",
          flush=True)

    llm = LLM(cfg["llm"])
    res = agents.discover_epics(llm, sampled)
    out = {"track": args.track, "reasoning": res.reasoning, "gaps": res.gaps,
           "dropped": res.dropped,
           "items": [e.model_dump(mode="json") for e in res.items],
           "elapsed_s": round(time.time() - t0, 1)}
    out_path = REPO / "data" / "outputs" / "epics_engagement.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")

    print(f"[{time.time()-t0:6.1f}s] {len(res.items)} EPICs kept, {res.dropped} dropped, "
          f"{len(res.gaps)} gaps -> {out_path.name}", flush=True)
    for e in res.items:
        print(f"  {e.id}: {e.title}  ->  \"{e.scope_statement}\"", flush=True)


if __name__ == "__main__":
    main()
