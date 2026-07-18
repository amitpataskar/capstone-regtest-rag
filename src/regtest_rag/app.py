"""Streamlit demo UI: run the RegTest-RAG workflow end-to-end and watch it live.

Design: the UI process never loads the LLM. Pipeline phases run as subprocesses of the
same stage-resumable CLI scripts (one code path for CLI and UI), each persisting state
to data/outputs/*.json after every model call — the UI simply re-reads those files on a
timer, so progress appears live as each call lands, and a killed run resumes safely.

Run:  streamlit run src/regtest_rag/app.py
"""
from __future__ import annotations
import json
import re
import subprocess
import sys
import time
from pathlib import Path

import streamlit as st

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from src.regtest_rag.config import load_settings                     # noqa: E402
from src.regtest_rag import evaluation, guardrails, ui_theme         # noqa: E402
from src.regtest_rag.prompts import PROMPT_VERSION                   # noqa: E402

OUT = REPO / "data" / "outputs"
DEFAULT_SCOPE = "Originator profile migration and validation"


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")[:50]


def load_json(path: Path):
    """State files are rewritten after every model call; tolerate a mid-write read."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


@st.cache_resource(show_spinner=False)
def index_count() -> int:
    try:
        import chromadb
        cfg = load_settings()
        client = chromadb.PersistentClient(path=cfg["paths"]["chroma_dir"])
        return client.get_or_create_collection("regtest").count()
    except Exception:
        return 0


@st.cache_resource(show_spinner="Loading embedder + reranker (first time ~1 min)...")
def get_retriever():
    from src.regtest_rag.indexing import Embedder, VectorStore
    from src.regtest_rag.retrieval import Reranker, TwoStageRetriever
    cfg = load_settings()
    emb = Embedder(cfg["embedding"]["model"], cfg["embedding"]["device"])
    store = VectorStore(cfg["paths"]["chroma_dir"], emb)
    rr = Reranker(cfg["reranker"]["model"], cfg["reranker"]["device"])
    return TwoStageRetriever(store, rr, cfg["retrieval"]["top_k"],
                             cfg["retrieval"]["rerank_top_n"])


def proc_running() -> bool:
    proc = st.session_state.get("proc")
    return proc is not None and proc.poll() is None


EXTERNAL_RUN_WINDOW_S = 900     # a state file untouched this long means no run is active


def external_run_active(slug: str) -> bool:
    """True when a pipeline run NOT launched by this UI looks active for this scope
    (its state file was written recently). Two concurrent runs would compete for the
    machine's memory and the second model load would fail — so the UI refuses to race."""
    if proc_running():
        return False
    for name in (f"pipeline_{slug}.json", f"redteam_{slug}.json", f"eval_{slug}.json"):
        try:
            if time.time() - (OUT / name).stat().st_mtime < EXTERNAL_RUN_WINDOW_S:
                return True
        except OSError:
            continue
    return False


def launch(scope: str, phases: str):
    log_path = OUT / "ui_run.log"
    handle = open(log_path, "a", encoding="utf-8")
    handle.write(f"\n\n===== UI launch {time.strftime('%Y-%m-%d %H:%M:%S')} "
                 f"| phases={phases} | scope={scope} =====\n")
    handle.flush()
    st.session_state.proc = subprocess.Popen(
        [sys.executable, "-u", str(REPO / "scripts" / "run_pipeline.py"),
         "--scope", scope, "--phases", phases],
        cwd=REPO, stdout=handle, stderr=subprocess.STDOUT)
    st.session_state.log_handle = handle          # keep the handle alive across reruns
    st.session_state.log_path = str(log_path)
    st.session_state.launched_phases = phases


def latest_log_section(path: Path, n: int = 40) -> str:
    """Only the most recent launch's output — old runs' errors must not haunt the view."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return "(no log yet)"
    if "===== UI launch" in text:
        text = "===== UI launch" + text.rsplit("===== UI launch", 1)[-1]
    return "\n".join(text.splitlines()[-n:]) or "(no log yet)"


# ----------------------------------------------------------------------------- layout
st.set_page_config(page_title="RegTest-RAG", page_icon=None, layout="wide")
st.markdown(ui_theme.CSS, unsafe_allow_html=True)
st.markdown(ui_theme.page_header(
    "RegTest-RAG Platform",
    "Regulation-grounded test generation",
    "Every artifact must cite the exact passage that justifies it — "
    "red-teamed and evaluated, not just generated."), unsafe_allow_html=True)
st.markdown(ui_theme.chips([
    ("prompts", PROMPT_VERSION),
    ("index", f"{index_count():,} chunks"),
    ("LLM", "Qwen 2.5 7B - local CPU"),
    ("retrieval", "bge-small + bge-reranker"),
    ("API cost", "$0.00"),
]), unsafe_allow_html=True)

with st.sidebar:
    st.header("Run the workflow")
    st.markdown("**1. Choose the scope** — discover EPICs from the engagement repository "
                "and click one, or type your own.")
    if "scope_box" not in st.session_state:
        st.session_state.scope_box = DEFAULT_SCOPE
    epics = load_json(OUT / "epics_engagement.json")
    if epics and epics.get("items"):
        for it in epics["items"]:
            if st.button(f"{it['id']} — {it['title']}", key=f"pick_{it['id']}",
                         use_container_width=True, help=it.get("description", "")):
                st.session_state.scope_box = it["scope_statement"]
                st.rerun()
    scope = st.text_input("Scope / EPIC", key="scope_box")
    slug = slugify(scope)

    allowed, reason = guardrails.check_request(scope)
    if allowed:
        st.success("Guardrails: scope accepted")
    else:
        st.error(f"Guardrails refused this scope: {reason}")

    running = proc_running()
    if running:
        st.info(f"Running: {st.session_state.get('launched_phases', '?')} "
                "(safe to keep watching - state updates after every model call)")
        if st.button("Stop current run"):
            st.session_state.proc.terminate()
            st.rerun()
    else:
        st.caption("Each phase is resumable - re-running skips completed work.")
        clear = True
        if external_run_active(slug):
            st.warning("A pipeline run outside this UI looks active for this scope "
                       "(state updated in the last 15 min). A second run would compete "
                       "for memory and its model load would fail.")
            clear = st.checkbox("Launch anyway - I'm sure nothing is running")
        if st.button("Run END-TO-END (generation -> red-team -> eval)",
                     disabled=not allowed or not clear, use_container_width=True):
            launch(scope, "generation,redteam,eval"); st.rerun()
        c1, c2, c3 = st.columns(3)
        if c1.button("Generate", disabled=not allowed or not clear):
            launch(scope, "generation"); st.rerun()
        if c2.button("Red-team", disabled=not clear):
            launch(scope, "redteam"); st.rerun()
        if c3.button("Evaluate", disabled=not clear):
            launch(scope, "eval"); st.rerun()
        if st.button("Discover EPICs from the engagement repository",
                     disabled=not clear, use_container_width=True):
            launch(scope, "discover"); st.rerun()
    auto = st.toggle("Auto-refresh while running", value=True)
    st.divider()
    st.caption("Heavy stages use a local 7B LLM on CPU (~5-12 min per call). "
               "The Retrieval tab is interactive and fast.")

pipe = load_json(OUT / f"pipeline_{slug}.json")
rt = load_json(OUT / f"redteam_{slug}.json")
ev = load_json(OUT / f"eval_{slug}.json")

# Stage stepper: where this scope sits in the end-to-end workflow.
_phases_running = st.session_state.get("launched_phases", "") if running else ""


def _state(done: bool, key: str) -> str:
    if running and key in _phases_running:
        return "active"
    return "done" if done else "pending"


st.markdown(ui_theme.stepper([
    ("1 · Discover EPICs", "scopes derived from the repository",
     _state(bool(epics and epics.get("items")), "discover")),
    ("2 · Generate", "FR → TR → scenarios → cases, citation-gated",
     _state(bool(pipe and any(k.startswith("cases[") for k in pipe.get("stages", {}))),
            "generation")),
    ("3 · Red-team", "critique → refine, lift measured",
     _state(bool(rt) and all(e["reports"] for e in rt.get("artifacts", {}).values()),
            "redteam")),
    ("4 · Evaluate", "traceability · blind judge · human",
     _state(bool(ev and (ev.get("judge") or ev.get("traceability"))), "eval")),
]), unsafe_allow_html=True)

tab_flow, tab_retr, tab_art, tab_rt, tab_eval = st.tabs(
    ["Live workflow", "Retrieval explorer", "Artifacts", "Red-team", "Evaluation"])

# --------------------------------------------------------------------- live workflow
with tab_flow:
    cards = [ui_theme.kpi("Indexed chunks", f"{index_count():,}", "cyan")]
    if pipe and pipe.get("stages"):
        stages = pipe["stages"].values()
        kept = sum(len(s["items"]) for s in stages)
        dropped = sum(s["dropped"] for s in stages)
        gaps_n = sum(len(s["gaps"]) for s in stages)
        cards += [
            ui_theme.kpi("Artifacts kept", str(kept), "blue"),
            ui_theme.kpi("Dropped by grounding gate", str(dropped),
                         "green" if dropped == 0 else "amber"),
            ui_theme.kpi("Spec gaps surfaced", str(gaps_n), "amber"),
        ]
    if rt:
        scored = [x for x in rt["artifacts"].values() if x["reports"]]
        if scored:
            b = sum(x["reports"][0]["score"] for x in scored) / len(scored)
            a = sum(x["reports"][-1]["score"] for x in scored) / len(scored)
            cards.append(ui_theme.kpi(
                "Critic lift", f"{a - b:+.3f}", "green" if a >= b else "red",
                f"{b:.2f} &rarr; {a:.2f} · {len(scored)}/{len(rt['artifacts'])} critiqued"))
    st.markdown(ui_theme.kpi_row(cards), unsafe_allow_html=True)

    g, r, e = st.columns(3)
    with g:
        st.subheader("1. Grounded generation")
        if pipe and pipe.get("stages"):
            for name, stg in pipe["stages"].items():
                t = pipe.get("timings_s", {}).get(name, "?")
                st.write(f"DONE - **{name}**: {len(stg['items'])} kept / "
                         f"{stg['dropped']} dropped / {len(stg['gaps'])} gaps ({t}s)")
        else:
            st.write("Not run yet for this scope.")
    with r:
        st.subheader("2. Red-team refine")
        if rt and rt.get("artifacts"):
            counts = {}
            scored = 0
            for a in rt["artifacts"].values():
                counts[a["status"]] = counts.get(a["status"], 0) + 1
                scored += bool(a["reports"])
            st.write(f"{scored}/{len(rt['artifacts'])} artifacts critiqued")
            st.markdown(" ".join(f"{ui_theme.status_pill(s)} &times; {n}"
                                 for s, n in sorted(counts.items())),
                        unsafe_allow_html=True)
        else:
            st.write("Not run yet for this scope.")
    with e:
        st.subheader("3. Evaluation")
        if ev and (ev.get("traceability") or ev.get("judge")):
            for set_name, bucket in ev.get("judge", {}).items():
                s = evaluation.summarize_judgements(bucket)
                st.write(f"- judge[{set_name}]: {s['n_judged']} judged, "
                         f"mean groundedness {s['mean_groundedness']}")
            for set_name, bucket in ev.get("traceability", {}).items():
                ok = sum(1 for t in bucket.values() if t["traceable"])
                st.write(f"- traceability[{set_name}]: {ok}/{len(bucket)} fully traceable")
        else:
            st.write("Not run yet for this scope.")
    st.divider()
    head_col, clear_col = st.columns([5, 1])
    head_col.subheader("Live run log")
    log_path = Path(st.session_state.get("log_path", OUT / "ui_run.log"))
    if clear_col.button("Clear log", disabled=running,
                        help="Remove output from previous runs"):
        try:
            log_path.write_text("", encoding="utf-8")
        except OSError:
            pass
        st.rerun()
    section = latest_log_section(log_path)
    failed_load = ("Failed to load model" in section or "Could not load the LLM" in section)
    if failed_load and not running:
        st.error("The last launch could not load the local LLM — almost always because "
                 "another pipeline run was already using the machine's memory. Wait for "
                 "the active run to finish, then launch again: every stage resumes from "
                 "saved state, so nothing was lost.")
        with st.expander("Show technical log"):
            st.code(section, language="text")
    else:
        st.code(section, language="text")
    if running:
        st.caption("Refreshing every few seconds while the run is active...")

# ----------------------------------------------------------------- retrieval explorer
with tab_retr:
    st.subheader("Two-stage retrieval, interactively")
    st.caption("Wide cheap recall by the bi-encoder, then the cross-encoder reranker "
               "keeps only the genuinely relevant passages.")
    q = st.text_input("Ask the corpus", value="How long does a bank have to resolve a "
                                              "consumer error claim?")
    track = st.radio("Grounding layer", ["both", "regulatory", "techno-functional"],
                     horizontal=True)
    if st.button("Retrieve", type="primary") and q.strip():
        retr = get_retriever()
        t = time.time()
        results = (retr.retrieve(q) if track == "both"
                   else retr.retrieve(q, track=track))
        st.caption(f"{len(results)} passages in {time.time()-t:.1f}s")
        for i, rch in enumerate(results, 1):
            head = (f"#{i}  rerank {rch.rerank_score:.3f} | vector {rch.vector_score:.3f} "
                    f"| [{rch.chunk.source}]")
            with st.expander(head, expanded=(i == 1)):
                st.write(rch.chunk.text[:1500])

# ------------------------------------------------------------------------- artifacts
with tab_art:
    st.subheader("Generated artifacts (with enforced citations)")
    if not pipe or not pipe.get("stages"):
        st.info("Run generation first.")
    else:
        for name, stg in pipe["stages"].items():
            st.markdown(f"**{name}**")
            for it in stg["items"]:
                label = f"{it['id']} - {it.get('title', '')}"
                if "case_type" in it:
                    label += f"  [{it['case_type']}]"
                with st.expander(label):
                    meta_pills = []
                    if it.get("track"):
                        meta_pills.append(ui_theme.status_pill(it["track"]))
                    if it.get("case_type"):
                        meta_pills.append(ui_theme.status_pill(it["case_type"]))
                    if meta_pills:
                        st.markdown(" ".join(meta_pills), unsafe_allow_html=True)
                    body = it.get("statement") or it.get("description") or ""
                    if body:
                        st.write(body)
                    for s in it.get("steps", []):
                        st.write(f"  step {s['step']}: {s['action']} -> {s['expected']}")
                    if it.get("expected_result"):
                        st.write(f"Expected: {it['expected_result']}")
                    for c in it.get("citations", []):
                        st.caption(f"cites [{c['source']}] \"{c['quote'][:160]}\"")
            gaps = stg.get("gaps", [])
            if gaps:
                with st.expander(f"gaps surfaced during {name} ({len(gaps)})"):
                    for gp in gaps:
                        issue = gp.get("issue", str(gp)) if isinstance(gp, dict) else str(gp)
                        kind = gp.get("kind", "?") if isinstance(gp, dict) else "?"
                        st.write(f"- ({kind}) {issue}")

# --------------------------------------------------------------------------- red-team
with tab_rt:
    st.subheader("Red-team critique -> refine (the headline metric)")
    if not rt or not any(a["reports"] for a in rt.get("artifacts", {}).values()):
        st.info("Run the red-team phase first.")
    else:
        arts = {a: e for a, e in rt["artifacts"].items() if e["reports"]}
        before = [e["reports"][0]["score"] for e in arts.values()]
        after = [e["reports"][-1]["score"] for e in arts.values()]
        m = lambda xs: sum(xs) / len(xs) if xs else 0.0
        c1, c2, c3 = st.columns(3)
        c1.metric("Mean critic score - before", f"{m(before):.3f}")
        c2.metric("Mean critic score - after", f"{m(after):.3f}",
                  delta=f"{m(after)-m(before):+.3f}")
        c3.metric("Artifacts refined",
                  sum(1 for e in arts.values() if len(e["reports"]) > 1))
        rows = [{"artifact": a, "type": e["artifact_type"],
                 "round-1": round(e["reports"][0]["score"], 2) if e["reports"] else None,
                 "final": round(e["reports"][-1]["score"], 2) if e["reports"] else None,
                 "rounds": e["rounds_used"], "status": e["status"]}
                for a, e in rt["artifacts"].items()]
        st.dataframe(rows, use_container_width=True)
        st.markdown("**Critiques**")
        for a, e in arts.items():
            n_crit = sum(len(rep["critiques"]) for rep in e["reports"])
            if not n_crit:
                continue
            with st.expander(f"{a}: {n_crit} critique(s)"):
                for rep in e["reports"]:
                    for c in rep["critiques"]:
                        st.write(f"- round {rep['round']} [{c['lens']}/{c['severity']}] "
                                 f"{c['issue']}  ->  {c['suggestion']}")

# -------------------------------------------------------------------------- evaluation
with tab_eval:
    st.subheader("Evaluation: traceability, blind judge, human calibration")
    if not ev or not (ev.get("traceability") or ev.get("judge")):
        st.info("Run the evaluation phase first.")
    else:
        cols = st.columns(max(1, len(ev.get("traceability", {})) or 1))
        for col, (set_name, bucket) in zip(cols, ev.get("traceability", {}).items()):
            ok = sum(1 for t in bucket.values() if t["traceable"])
            pct = 100.0 * ok / len(bucket) if bucket else 0.0
            col.metric(f"Traceability - {set_name}", f"{pct:.0f}%",
                       help="Every citation resolves to an indexed chunk and at least "
                            "one quote appears verbatim (target >= 90%)")
        jcols = st.columns(max(1, len(ev.get("judge", {})) or 1))
        for col, (set_name, bucket) in zip(jcols, ev.get("judge", {}).items()):
            s = evaluation.summarize_judgements(bucket)
            col.metric(f"Judge groundedness - {set_name}", s["mean_groundedness"],
                       help=f"verdicts: {s['verdicts']} | ungrounded rate "
                            f"{s['pct_ungrounded']}% (hallucination target <= 5%)")
        if ev.get("human"):
            n = len(ev["human"])
            agree = sum(1 for h in ev["human"].values() if h["agrees"])
            st.metric("Human agreement with judge", f"{100.0*agree/n:.0f}%")
        else:
            st.caption(f"Human calibration pending: fill data/outputs/human_review_{slug}.csv "
                       "and re-run the evaluation phase.")

# ------------------------------------------------------------------------ auto-refresh
if auto and proc_running():
    time.sleep(3)
    st.rerun()
