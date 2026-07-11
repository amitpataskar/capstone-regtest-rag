"""CLI: Slice 2 — grounded generation, STAGE-RESUMABLE.

Each stage runs in its own process and persists state, so heavy CPU-inference bursts stay
short (one ~6-min LLM call per writer invocation) and a run can resume after any stop.

Stages:  freqs -> treqs -> scenarios -> cases      (run one at a time, in order)

Usage:
  python -u scripts/generate_tests.py --scope "Originator profile migration and validation" --stage freqs
  python -u scripts/generate_tests.py --scope "..." --stage treqs
  python -u scripts/generate_tests.py --scope "..." --stage scenarios [--max-reqs 2]
  python -u scripts/generate_tests.py --scope "..." --stage cases     [--max-scenarios 2]

State:   data/outputs/pipeline_<slug>.json   (artifacts + reasoning/gaps + timings)
Report:  data/outputs/pipeline_<slug>.md     (regenerated after every stage)
"""
import sys, json, time, argparse, re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from src.regtest_rag.config import load_settings
from src.regtest_rag.indexing import Embedder, VectorStore
from src.regtest_rag.retrieval import Reranker, TwoStageRetriever
from src.regtest_rag.generation import LLM
from src.regtest_rag.schemas import (FunctionalRequirement, TechnicalRequirement, TestScenario)
from src.regtest_rag import agents, guardrails

# Context blend implements the locked 60/40 balance at retrieval level.
BLEND = {"techno-functional": 4, "regulatory": 2}


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")[:50]


def blended_retrieve(retr, query: str):
    merged = []
    for track, n in BLEND.items():
        merged.extend(retr.retrieve(query, track=track)[:n])
    return merged


def load_state(path: Path, scope: str) -> dict:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"scope": scope, "stages": {}, "timings_s": {}}


def record(state: dict, name: str, res, dt: float):
    state["timings_s"][name] = round(dt, 1)
    state["stages"][name] = {
        "reasoning": res.reasoning, "gaps": res.gaps, "dropped": res.dropped,
        "parse_failure": res.parse_failure,
        "items": [i.model_dump(mode="json") for i in res.items],
    }
    print(f"  {name}: {len(res.items)} kept, {res.dropped} dropped, "
          f"{len(res.gaps)} gaps ({dt:.0f}s)", flush=True)


def write_report(state: dict, md_path: Path):
    lines = [f"# Generated Test Suite - {state['scope']}", "",
             "Pipeline: guardrails -> blended retrieval (60/40) -> FR -> TR -> SC -> TC "
             "(stage-resumable)", ""]
    track_counts = {}
    for name, st in state["stages"].items():
        lines.append(f"## {name}  ({state['timings_s'].get(name,'?')}s, "
                     f"{len(st['items'])} kept / {st['dropped']} dropped)")
        if st["reasoning"]:
            lines.append(f"_Reasoning: {st['reasoning']}_")
        for g in st["gaps"]:
            issue = g.get("issue", "") if isinstance(g, dict) else str(g)
            kind = g.get("kind", "?") if isinstance(g, dict) else "?"
            lines.append(f"- GAP ({kind}): {issue}")
        for it in st["items"]:
            track = it.get("track", "?")
            track_counts[track] = track_counts.get(track, 0) + 1
            body = it.get("statement") or it.get("description") or it.get("expected_result", "")
            cites = "; ".join(c["source"] for c in it.get("citations", []))
            ctype = f" [{it['case_type']}]" if "case_type" in it else ""
            lines.append(f"- **{it['id']}**{ctype} {it.get('title','')} - {body}  _(cites: {cites})_")
        lines.append("")
    lines.append(f"Track mix: {track_counts}")
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return track_counts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scope", required=True)
    ap.add_argument("--stage", required=True,
                    choices=["freqs", "treqs", "scenarios", "cases", "report"])
    ap.add_argument("--max-reqs", type=int, default=2)
    ap.add_argument("--max-scenarios", type=int, default=2)
    args = ap.parse_args()

    cfg = load_settings()
    t0 = time.time()
    out_dir = REPO / "data" / "outputs"
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = slugify(args.scope)
    state_path = out_dir / f"pipeline_{slug}.json"
    md_path = out_dir / f"pipeline_{slug}.md"
    state = load_state(state_path, args.scope)

    if args.stage == "report":
        print("Track mix:", write_report(state, md_path), flush=True)
        return

    allowed, reason = guardrails.check_request(args.scope)
    if not allowed:
        print(reason); sys.exit(1)

    emb = Embedder(cfg["embedding"]["model"], cfg["embedding"]["device"])
    store = VectorStore(cfg["paths"]["chroma_dir"], emb)
    rr = Reranker(cfg["reranker"]["model"], cfg["reranker"]["device"])
    retr = TwoStageRetriever(store, rr, cfg["retrieval"]["top_k"], cfg["retrieval"]["rerank_top_n"])
    llm = LLM(cfg["llm"])
    print(f"[{time.time()-t0:5.1f}s] models ready; stage={args.stage}", flush=True)

    if args.stage == "freqs":
        ctx = blended_retrieve(retr, args.scope)
        allowed, reason = guardrails.check_request(args.scope, ctx,
                                                   cfg["retrieval"]["min_grounding_score"])
        if not allowed:
            print(reason); sys.exit(1)
        ts = time.time()
        res = agents.write_functional_requirements(llm, args.scope, ctx)
        record(state, "functional_requirements", res, time.time() - ts)

    elif args.stage == "treqs":
        ctx = blended_retrieve(retr, args.scope)
        ts = time.time()
        res = agents.write_technical_requirements(llm, args.scope, ctx)
        record(state, "technical_requirements", res, time.time() - ts)

    elif args.stage == "scenarios":
        freqs = [FunctionalRequirement.model_validate(i)
                 for i in state["stages"].get("functional_requirements", {}).get("items", [])]
        treqs = [TechnicalRequirement.model_validate(i)
                 for i in state["stages"].get("technical_requirements", {}).get("items", [])]
        reqs = (freqs + treqs)[: args.max_reqs]
        if not reqs:
            print("No requirements in state - run freqs/treqs first."); sys.exit(1)
        for req in reqs:
            ctx = blended_retrieve(retr, f"{args.scope}: {req.statement}")
            ts = time.time()
            res = agents.write_scenarios(llm, req, ctx)
            record(state, f"scenarios[{req.id}]", res, time.time() - ts)

    elif args.stage == "cases":
        scenarios = []
        for name, st in state["stages"].items():
            if name.startswith("scenarios["):
                scenarios += [TestScenario.model_validate(i) for i in st["items"]]
        scenarios = scenarios[: args.max_scenarios]
        if not scenarios:
            print("No scenarios in state - run the scenarios stage first."); sys.exit(1)
        for sc in scenarios:
            ctx = blended_retrieve(retr, f"{sc.title}. {sc.description}")
            ts = time.time()
            res = agents.write_cases(llm, sc, ctx)
            record(state, f"cases[{sc.id}]", res, time.time() - ts)

    state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
    print("Track mix:", write_report(state, md_path), flush=True)
    print(f"[{time.time()-t0:5.1f}s] stage '{args.stage}' complete | state: {state_path.name}",
          flush=True)


if __name__ == "__main__":
    main()
