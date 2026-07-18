"""CLI: Slice 3 — red-team critique + threshold-gated refinement, STAGE-RESUMABLE.

Drives red_team.critique/refine over every artifact produced by generate_tests.py,
persisting state after EVERY LLM call — a killed run loses at most the in-flight call.
Re-running any stage skips completed work.

Stages:
  critique  round-1 critique for every artifact that lacks one (the "before" picture)
  refine    one refine + re-critique round for every artifact below the pass threshold
  auto      critique, then refine rounds up to critique.max_rounds, then report
  report    lift summary -> data/outputs/redteam_<slug>.md (no LLM calls)

Usage:
  python -u scripts/run_redteam.py --scope "Originator profile migration and validation" --stage auto
  python -u scripts/run_redteam.py --scope "..." --stage critique --limit 1     # smoke test

State:  data/outputs/redteam_<slug>.json   Report: data/outputs/redteam_<slug>.md
"""
import sys, json, time, argparse, re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from src.regtest_rag.config import load_settings
from src.regtest_rag.indexing import Embedder, VectorStore
from src.regtest_rag.retrieval import Reranker, TwoStageRetriever
from src.regtest_rag.generation import LLM
from src.regtest_rag.schemas import (ArtifactType, FunctionalRequirement,
                                     TechnicalRequirement, TestScenario, TestCase,
                                     RefinementRecord)
from src.regtest_rag import red_team

# Same 60/40 context blend as generation, so the critic judges an artifact against the
# same grounding mix its writer saw.
BLEND = {"techno-functional": 4, "regulatory": 2}

SCHEMAS = {
    "functional_requirement": FunctionalRequirement,
    "technical_requirement": TechnicalRequirement,
    "scenario": TestScenario,
    "test_case": TestCase,
}


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")[:50]


def blended_retrieve(retr, query: str):
    merged = []
    for track, n in BLEND.items():
        merged.extend(retr.retrieve(query, track=track)[:n])
    return merged


def collect_artifacts(pipe: dict, scope: str) -> dict:
    """Flatten the generation state into {artifact_id: entry} with the retrieval query
    each artifact's writer used — the critic must judge against comparable context."""
    stages = pipe.get("stages", {})
    reqs = (stages.get("functional_requirements", {}).get("items", []) +
            stages.get("technical_requirements", {}).get("items", []))
    scenarios = []
    for name, st in stages.items():
        if name.startswith("scenarios["):
            scenarios += st.get("items", [])
    out = {}
    for it in stages.get("functional_requirements", {}).get("items", []):
        out[it["id"]] = {"artifact_type": "functional_requirement", "query": scope, "original": it}
    for it in stages.get("technical_requirements", {}).get("items", []):
        out[it["id"]] = {"artifact_type": "technical_requirement", "query": scope, "original": it}
    for it in scenarios:
        req = next((r for r in reqs if r["id"] == it.get("requirement_id")), None)
        q = f"{scope}: {req['statement']}" if req else scope
        out[it["id"]] = {"artifact_type": "scenario", "query": q, "original": it}
    for name, st in stages.items():
        if not name.startswith("cases["):
            continue
        for it in st.get("items", []):
            sc = next((s for s in scenarios if s["id"] == it.get("scenario_id")), None)
            q = f"{sc['title']}. {sc['description']}" if sc else scope
            out[it["id"]] = {"artifact_type": "test_case", "query": q, "original": it}
    return out


def load_state(path: Path, pipe: dict, scope: str, cfg: dict) -> dict:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    crit = cfg["critique"]
    entries = {}
    for aid, meta in collect_artifacts(pipe, scope).items():
        entries[aid] = {**meta, "current": meta["original"], "reports": [],
                        "refinements": [], "rounds_used": 0,
                        "pending_recheck": False, "pending": None, "status": "pending"}
    return {"scope": scope, "lenses": crit["lenses"], "max_rounds": int(crit["max_rounds"]),
            "pass_threshold": float(crit["pass_threshold"]),
            "artifacts": entries, "timings_s": {}}


def save(state: dict, path: Path):
    path.write_text(json.dumps(state, indent=2), encoding="utf-8")


def as_model(entry: dict):
    return SCHEMAS[entry["artifact_type"]].model_validate(entry["current"])


def run_critique(llm, entry, state, aid, retr, rnd: int) -> bool:
    """One critic call + persistence. Returns False on parse failure."""
    ctx = blended_retrieve(retr, entry["query"])
    t = time.time()
    rep = red_team.critique(llm, as_model(entry), ArtifactType(entry["artifact_type"]),
                            ctx, state["lenses"], rnd,
                            pass_threshold=state["pass_threshold"])
    state["timings_s"][f"{aid}.critique{rnd}"] = round(time.time() - t, 1)
    if rep is None:
        entry["status"] = "critic_parse_failure"
        return False
    entry["reports"].append(rep.model_dump(mode="json"))
    entry["status"] = "passed" if rep.passed else "needs_refine"
    return True


def finish_recheck(llm, entry, state, aid, retr):
    """Re-critique after a refine call (also crash recovery for a killed re-check)."""
    rnd = len(entry["reports"]) + 1
    ok = run_critique(llm, entry, state, aid, retr, rnd)
    pend = entry.get("pending") or {}
    if ok:
        after = entry["reports"][-1]["score"]
        entry["refinements"].append(RefinementRecord(
            target_id=aid, artifact_type=ArtifactType(entry["artifact_type"]),
            round=pend.get("round", entry["rounds_used"]),
            before_score=pend.get("before_score", 0.0), after_score=after,
            changed=pend.get("changed", False)).model_dump(mode="json"))
        if entry["status"] == "needs_refine" and entry["rounds_used"] >= state["max_rounds"]:
            entry["status"] = "exhausted"
    entry["pending_recheck"] = False
    entry["pending"] = None


def stage_critique(llm, state, retr, limit, state_path):
    done = 0
    for aid, entry in state["artifacts"].items():
        if limit and done >= limit:
            break
        if entry["pending_recheck"]:                      # crash recovery
            finish_recheck(llm, entry, state, aid, retr)
            save(state, state_path); done += 1
            print(f"  {aid}: recovered re-check -> {entry['status']}", flush=True)
        elif not entry["reports"] and entry["status"] == "pending":
            run_critique(llm, entry, state, aid, retr, rnd=1)
            save(state, state_path); done += 1
            score = entry["reports"][-1]["score"] if entry["reports"] else "n/a"
            print(f"  {aid}: round-1 score={score} -> {entry['status']}", flush=True)
    return done


def stage_refine(llm, state, retr, limit, state_path):
    done = 0
    for aid, entry in state["artifacts"].items():
        if limit and done >= limit:
            break
        if entry["pending_recheck"]:                      # crash recovery first
            finish_recheck(llm, entry, state, aid, retr)
            save(state, state_path); done += 1
            print(f"  {aid}: recovered re-check -> {entry['status']}", flush=True)
            continue
        if entry["status"] != "needs_refine" or entry["rounds_used"] >= state["max_rounds"]:
            continue
        ctx = blended_retrieve(retr, entry["query"])
        before = entry["reports"][-1]
        rep = red_team.CritiqueReport.model_validate(before)
        t = time.time()
        refined = red_team.refine(llm, as_model(entry), rep, ctx)
        entry["rounds_used"] += 1
        state["timings_s"][f"{aid}.refine{entry['rounds_used']}"] = round(time.time() - t, 1)
        changed = refined is not None
        if changed:
            entry["current"] = refined.model_dump(mode="json")
        entry["pending_recheck"] = True
        entry["pending"] = {"before_score": before["score"], "changed": changed,
                            "round": entry["rounds_used"]}
        save(state, state_path)                            # kill-safe point between the two calls
        finish_recheck(llm, entry, state, aid, retr)
        save(state, state_path); done += 1
        final = entry["reports"][-1]["score"] if entry["reports"] else "n/a"
        print(f"  {aid}: refine round {entry['rounds_used']} "
              f"({before['score']} -> {final}, changed={changed}) -> {entry['status']}",
              flush=True)
    return done


def write_report(state: dict, md_path: Path):
    arts = state["artifacts"]
    scored = {a: e for a, e in arts.items() if e["reports"]}
    before = [e["reports"][0]["score"] for e in scored.values()]
    after = [e["reports"][-1]["score"] for e in scored.values()]
    mean = lambda xs: sum(xs) / len(xs) if xs else 0.0
    lift = mean(after) - mean(before)
    lens_counts, high_issues, seeded_hits = {}, [], []
    for aid, e in scored.items():
        for rep in e["reports"]:
            for c in rep["critiques"]:
                lens_counts[c["lens"]] = lens_counts.get(c["lens"], 0) + 1
                if c["severity"] == "high":
                    high_issues.append((aid, c["lens"], c["issue"]))
                blob = (c["issue"] + " " + c.get("suggestion", "")).replace(",", "")
                if "250" in blob and "200" in blob:
                    seeded_hits.append((aid, c["issue"]))
    lines = [f"# Red-Team Critique & Refinement - {state['scope']}", "",
             f"Lenses: {', '.join(state['lenses'])} | pass threshold "
             f"{state['pass_threshold']} | max rounds {state['max_rounds']}", "",
             "## Headline: lift from red-teaming",
             f"- Mean critic score BEFORE refinement (round 1): **{mean(before):.3f}**",
             f"- Mean critic score AFTER refinement (final):   **{mean(after):.3f}**",
             f"- **Lift: {lift:+.3f}** across {len(scored)} artifacts "
             f"({sum(1 for e in scored.values() if len(e['reports']) > 1)} refined)", "",
             "## Per-artifact outcomes",
             "| Artifact | Type | Round-1 | Final | Rounds | Status |",
             "|---|---|---|---|---|---|"]
    for aid, e in arts.items():
        r1 = f"{e['reports'][0]['score']:.2f}" if e["reports"] else "-"
        fin = f"{e['reports'][-1]['score']:.2f}" if e["reports"] else "-"
        lines.append(f"| {aid} | {e['artifact_type']} | {r1} | {fin} | "
                     f"{e['rounds_used']} | {e['status']} |")
    lines += ["", f"## Critique volume by lens: {lens_counts}", ""]
    if high_issues:
        lines.append("## High-severity findings")
        for aid, lens, issue in high_issues[:20]:
            lines.append(f"- **{aid}** [{lens}] {issue}")
        lines.append("")
    lines.append("## Seeded-contradiction check ($250k vs $200k limit)")
    if seeded_hits:
        lines.append("The critic SURFACED the seeded limit conflict:")
        for aid, issue in seeded_hits[:5]:
            lines.append(f"- **{aid}**: {issue}")
    else:
        lines.append("Not surfaced by the critic in this run (conflicting documents may not "
                     "have co-occurred in context) - recorded honestly as a limitation.")
    counts = {}
    for e in arts.values():
        counts[e["status"]] = counts.get(e["status"], 0) + 1
    lines += ["", f"Status counts: {counts}", ""]
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return mean(before), mean(after), counts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scope", required=True)
    ap.add_argument("--stage", required=True, choices=["critique", "refine", "auto", "report"])
    ap.add_argument("--limit", type=int, default=0, help="max artifacts this invocation (0 = all)")
    args = ap.parse_args()

    cfg = load_settings()
    t0 = time.time()
    out_dir = REPO / "data" / "outputs"
    slug = slugify(args.scope)
    pipe_path = out_dir / f"pipeline_{slug}.json"
    state_path = out_dir / f"redteam_{slug}.json"
    md_path = out_dir / f"redteam_{slug}.md"
    if not pipe_path.exists():
        print(f"No generation state at {pipe_path} - run generate_tests.py first."); sys.exit(1)
    pipe = json.loads(pipe_path.read_text(encoding="utf-8"))
    state = load_state(state_path, pipe, args.scope, cfg)
    save(state, state_path)

    if args.stage == "report":
        b, a, counts = write_report(state, md_path)
        print(f"Lift: {b:.3f} -> {a:.3f} | {counts} | report: {md_path.name}", flush=True)
        return

    emb = Embedder(cfg["embedding"]["model"], cfg["embedding"]["device"])
    store = VectorStore(cfg["paths"]["chroma_dir"], emb)
    rr = Reranker(cfg["reranker"]["model"], cfg["reranker"]["device"])
    retr = TwoStageRetriever(store, rr, cfg["retrieval"]["top_k"], cfg["retrieval"]["rerank_top_n"])
    llm = LLM(cfg["llm"])
    print(f"[{time.time()-t0:5.1f}s] models ready; stage={args.stage} "
          f"({len(state['artifacts'])} artifacts)", flush=True)

    if args.stage == "critique":
        n = stage_critique(llm, state, retr, args.limit, state_path)
        print(f"critique stage: {n} artifacts processed", flush=True)
    elif args.stage == "refine":
        n = stage_refine(llm, state, retr, args.limit, state_path)
        print(f"refine stage: {n} artifacts processed", flush=True)
    elif args.stage == "auto":
        n = stage_critique(llm, state, retr, args.limit, state_path)
        print(f"auto: critique pass processed {n}", flush=True)
        for rnd in range(state["max_rounds"]):
            n = stage_refine(llm, state, retr, args.limit, state_path)
            print(f"auto: refine round {rnd+1} processed {n}", flush=True)
            if n == 0:
                break

    b, a, counts = write_report(state, md_path)
    save(state, state_path)
    print(f"[{time.time()-t0:6.1f}s] done | lift {b:.3f} -> {a:.3f} | {counts}", flush=True)


if __name__ == "__main__":
    main()
