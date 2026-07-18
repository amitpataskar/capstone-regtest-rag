"""CLI: systematic evaluation over the generated + red-teamed artifacts, STAGE-RESUMABLE.

Evaluates BOTH artifact sets when the red-team state exists — "original" (as generated)
and "refined" (after the critique->refine loop) — so the judge's before/after delta
independently corroborates the critic's lift metric. Judge state persists after every
LLM call; re-running skips completed judgements.

Stages:
  traceability  deterministic citation verification against the live index (no LLM)
  judge         blind LLM-as-judge groundedness, both sets (resumable)
  human         export the human-review CSV; also ingests filled-in labels on re-run
  report        eval_<slug>.md with metrics vs targets (no LLM)
  auto          traceability -> judge -> human -> report

Usage:
  python -u scripts/run_eval.py --scope "Originator profile migration and validation" --stage auto
  python -u scripts/run_eval.py --scope "..." --stage judge --limit 2      # smoke
"""
import sys, json, time, argparse, re, csv
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from src.regtest_rag.config import load_settings
from src.regtest_rag.indexing import Embedder, VectorStore
from src.regtest_rag.generation import LLM
from src.regtest_rag import evaluation


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")[:50]


def collect_sets(out_dir: Path, slug: str) -> dict:
    """{'original': {aid: artifact}, 'refined': {aid: artifact}} from the state files.
    Falls back to generation state alone when the red-team has not run yet."""
    rt_path = out_dir / f"redteam_{slug}.json"
    if rt_path.exists():
        rt = json.loads(rt_path.read_text(encoding="utf-8"))
        arts = rt["artifacts"]
        return {"original": {a: e["original"] for a, e in arts.items()},
                "refined": {a: e["current"] for a, e in arts.items()}}
    pipe_path = out_dir / f"pipeline_{slug}.json"
    if not pipe_path.exists():
        print(f"No pipeline state at {pipe_path} - run generate_tests.py first."); sys.exit(1)
    pipe = json.loads(pipe_path.read_text(encoding="utf-8"))
    original = {}
    for st in pipe.get("stages", {}).values():
        for it in st.get("items", []):
            original[it["id"]] = it
    return {"original": original}


def load_state(path: Path, scope: str) -> dict:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"scope": scope, "traceability": {}, "judge": {}, "human": {}, "timings_s": {}}


def save(state: dict, path: Path):
    path.write_text(json.dumps(state, indent=2), encoding="utf-8")


def stage_traceability(state, sets, store):
    for set_name, artifacts in sets.items():
        bucket = state["traceability"].setdefault(set_name, {})
        for aid, art in artifacts.items():
            bucket[aid] = evaluation.traceability(art, store)
        n = len(bucket)
        ok = sum(1 for t in bucket.values() if t["traceable"])
        print(f"  traceability[{set_name}]: {ok}/{n} artifacts fully traceable", flush=True)


def stage_judge(llm, state, sets, store, limit, state_path):
    done = 0
    for set_name, artifacts in sets.items():
        bucket = state["judge"].setdefault(set_name, {})
        for aid, art in artifacts.items():
            if aid in bucket:                       # resumability: skip judged artifacts
                continue
            if limit and done >= limit:
                return done
            t = time.time()
            verdict = evaluation.judge_artifact(llm, art, evaluation.evidence_block(art, store))
            state["timings_s"][f"judge.{set_name}.{aid}"] = round(time.time() - t, 1)
            bucket[aid] = verdict                   # None stays None: visible parse failure
            save(state, state_path)                 # kill-safe after every call
            done += 1
            desc = f"{verdict['verdict']} ({verdict['groundedness']:.2f})" if verdict else "PARSE FAILURE"
            print(f"  judge[{set_name}] {aid}: {desc}", flush=True)
    return done


def stage_human(state, sets, out_dir: Path, slug: str, subset_size: int):
    """Export the review sheet; on re-run, ingest any labels the reviewer has filled in."""
    csv_path = out_dir / f"human_review_{slug}.csv"
    if csv_path.exists():                           # ingest pass
        with open(csv_path, newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                label = (row.get("human_agrees_with_judge") or "").strip().lower()
                if label:
                    state["human"][f"{row['set']}.{row['artifact_id']}"] = {
                        "agrees": label in ("y", "yes", "true", "1"),
                        "notes": (row.get("human_notes") or "").strip()}
        print(f"  human: ingested {len(state['human'])} filled labels from {csv_path.name}",
              flush=True)
        return
    rows = []
    for set_name, artifacts in sets.items():
        judged = state["judge"].get(set_name, {})
        for aid, art in artifacts.items():
            j = judged.get(aid)
            cit = (art.get("citations") or [{}])[0]
            rows.append({
                "set": set_name, "artifact_id": aid,
                "title": art.get("title", ""),
                "claim_text": art.get("statement") or art.get("description")
                              or art.get("expected_result", ""),
                "citation_source": cit.get("source", ""),
                "citation_quote": cit.get("quote", ""),
                "judge_verdict": j["verdict"] if j else "",
                "judge_groundedness": j["groundedness"] if j else "",
                "human_agrees_with_judge": "", "human_notes": "",
            })
    rows = rows[:subset_size * 2]                   # both sets, capped by configured size
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    print(f"  human: exported {len(rows)} rows to {csv_path.name} - fill "
          f"'human_agrees_with_judge' (y/n) and re-run --stage human", flush=True)


def write_report(state, sets, md_path: Path):
    lines = [f"# Evaluation Report - {state['scope']}", "",
             "Nets: deterministic traceability | blind LLM-judge | human calibration", ""]
    lines.append("## 1. Citation traceability (deterministic, target >= 90%)")
    for set_name, bucket in state["traceability"].items():
        n = len(bucket)
        ok = sum(1 for t in bucket.values() if t["traceable"])
        cit_n = sum(t["n_citations"] for t in bucket.values())
        cit_found = sum(t["n_chunk_found"] for t in bucket.values())
        cit_quote = sum(t["n_quote_verbatim"] for t in bucket.values())
        pct = 100.0 * ok / n if n else 0.0
        lines.append(f"- **{set_name}**: {ok}/{n} artifacts fully traceable (**{pct:.0f}%**) | "
                     f"citations: {cit_found}/{cit_n} resolve to indexed chunks, "
                     f"{cit_quote}/{cit_n} quote-verbatim")
    lines.append("")
    lines.append("## 2. LLM-judge groundedness (blind; hallucination target <= 5%)")
    summaries = {}
    for set_name, bucket in state["judge"].items():
        s = evaluation.summarize_judgements(bucket)
        summaries[set_name] = s
        lines.append(f"- **{set_name}**: mean groundedness **{s['mean_groundedness']}** "
                     f"({s['n_judged']} judged) | verdicts {s['verdicts']} | "
                     f"ungrounded rate **{s['pct_ungrounded']}%** | "
                     f"any-unsupported-claim rate {s['pct_with_unsupported_claim']}%")
    if {"original", "refined"} <= summaries.keys():
        d = summaries["refined"]["mean_groundedness"] - summaries["original"]["mean_groundedness"]
        lines.append(f"- **Judge-measured lift from red-teaming: {d:+.3f}** "
                     "(independent of the critic's own scores)")
    lines.append("")
    lines.append("## 3. Human calibration of the judge")
    if state["human"]:
        n = len(state["human"])
        agree = sum(1 for h in state["human"].values() if h["agrees"])
        lines.append(f"- {agree}/{n} human labels agree with the judge "
                     f"(**{100.0*agree/n:.0f}%** agreement)")
    else:
        lines.append("- Pending: fill human_review CSV and re-run --stage human, then --stage report")
    lines.append("")
    md_path.write_text("\n".join(lines), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scope", required=True)
    ap.add_argument("--stage", required=True,
                    choices=["traceability", "judge", "human", "report", "auto"])
    ap.add_argument("--limit", type=int, default=0, help="max judge calls this run (0 = all)")
    args = ap.parse_args()

    cfg = load_settings()
    t0 = time.time()
    out_dir = REPO / "data" / "outputs"
    slug = slugify(args.scope)
    state_path = out_dir / f"eval_{slug}.json"
    md_path = out_dir / f"eval_{slug}.md"
    sets = collect_sets(out_dir, slug)
    state = load_state(state_path, args.scope)

    needs_store = args.stage in ("traceability", "judge", "auto")
    store = None
    if needs_store:
        emb = Embedder(cfg["embedding"]["model"], cfg["embedding"]["device"])
        store = VectorStore(cfg["paths"]["chroma_dir"], emb)
        print(f"[{time.time()-t0:5.1f}s] index ready ({store.count()} chunks); "
              f"sets: {', '.join(f'{k}({len(v)})' for k, v in sets.items())}", flush=True)

    if args.stage in ("traceability", "auto"):
        stage_traceability(state, sets, store)
        save(state, state_path)
    if args.stage in ("judge", "auto"):
        llm = LLM(cfg["llm"])
        n = stage_judge(llm, state, sets, store, args.limit, state_path)
        print(f"judge stage: {n} artifacts judged this run", flush=True)
    if args.stage in ("human", "auto"):
        stage_human(state, sets, out_dir, slug, int(cfg["evaluation"]["human_subset_size"]))
        save(state, state_path)
    if args.stage in ("report", "auto"):
        write_report(state, sets, md_path)
        print(f"report: {md_path.name}", flush=True)

    save(state, state_path)
    print(f"[{time.time()-t0:6.1f}s] done", flush=True)


if __name__ == "__main__":
    main()
