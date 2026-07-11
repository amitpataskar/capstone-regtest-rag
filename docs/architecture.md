# Architecture & Design Decisions

## What this is (and what it is NOT)
This is **not** "ask a chatbot to write test cases." The surface output (requirements, test
cases) is approximated by public GenAI tools. The value comes from a
**grounded, measured, self-correcting system**: two-stage retrieval with a reranker, enforced
citations, a red-team critique loop with measured lift, and quantified hallucination evaluation.
The measured results, not the generated text, are the evidence for every claim.

## The three headline measured results (the proof it is a system, not a chatbot)
1. **Reranker uplift** — retrieval precision with the cross-encoder vs naive cosine.
2. **Groundedness / hallucination** — Ragas/TruLens + an LLM-judge calibrated to a human subset.
3. **Lift from red-teaming** — groundedness / hallucination / coverage, before vs after the
   critique->refine loop. (A null result here is still a valid finding if rigorously measured.)

## Scope: CORE vs STRETCH (depth over breadth)
CORE (the measured spine — must be rigorous and measured):
- corpus engineering (parse/cleanse -> semantic overlapping chunking -> embed -> Chroma)
- two-stage retrieval + cross-encoder reranker (measured uplift)
- grounded generation with enforced citations: functional reqs -> technical reqs -> scenarios -> cases
- red-team critique -> refine loop (measured lift) -- the headline
- evaluation: Ragas/TruLens + LLM-judge + human subset + traceability accuracy
- guardrails; engineering rigor (modular, reproducible, local models, index refresh)

STRETCH (clearly labelled; only after core is rigorous):
- test data generation + execution vs deterministic NACHA simulator + seeded-defect detection
- domain-agnostic demo on a 2nd corpus (engine is agnostic by design; demoed, not a core claim)
- multi-lens red-team panel (beyond the single multi-lens critic)

## Dual-grounding (60/40 toward techno-functional)
- Layer A — real public regulation (data/corpus): the real public corpus; grounds regulatory tests (~40%).
- Layer B — fictional engagement KB (data/knowledge/engagement): synthetic SUT spec; grounds techno-functional tests (~60%).
- Every artifact is tagged `regulatory | functional | technical` and cites its source(s).

## Pipeline (honest framing)
```
knowledge sources -> parse/cleanse -> semantic chunk -> embed -> Chroma index
  -> guardrails (in-scope / adversarial)
  -> retrieve + CROSS-ENCODER RERANK            *** measured uplift ***
  -> grounded generation pipeline (one local LLM, role prompts):
       functional reqs -> technical reqs -> scenarios -> test cases   (enforced citations)
  -> RED-TEAM critic (lenses: grounding, coverage, contradiction)
       -> refine loop (max 2 rounds, stop at score >= 0.80)           *** measured lift ***
  -> evaluation: Ragas/TruLens + LLM-judge (human-calibrated) + traceability
  -> [STRETCH] test data -> deterministic simulator -> seeded-defect detection
```
**Where the "agentic" behaviour honestly comes from:** the critique->refine loop, the retrieval
routing across two corpora, and the guardrails — NOT the sequential writer stages (those are a
grounded generation pipeline). We do not over-claim "autonomous agents".

## Three-layer separation (keeps the engine reusable)
- Layer 1 ENGINE — generic pipeline; knows nothing about any domain (reads `knowledge.sources`).
- Layer 2 KNOWLEDGE — pluggable sources: real regs + synthetic engagement KB.
- Layer 3 STANDARD — NACHA format / SEC / return / NOC codes (public; used in stretch execution).
Moving to a real engagement later = swap Layer 2 only. (Agnosticism is a design property; the
*committed, evaluated* instance is ACH, which protects the "real corpus" data gate.)

## Key decisions
| Decision | Choice | Why |
|---|---|---|
| Differentiator | measured system, not output | output alone = chatbot; the value = engineering + measurement |
| Requirements | generated live, grounded, cited | traceability spine + 60/40 balance |
| Retrieval | vector + cross-encoder rerank | mandatory precision; measured uplift; less hallucination |
| Red-team | single critic, multi-lens, measured lift | the headline; bounded (max 2 rounds, thr 0.80) |
| Evaluation | Ragas/TruLens + judge + human subset | quantified groundedness/hallucination, not vibes |
| LLM | local Qwen 7B (GGUF) | no cash cost; API only as capped fallback |
| Agnostic / execution / panel | STRETCH | protect depth on the core within ~30-40h |

## Reproducibility & embedding-rot
Pinned deps, local models, clean-machine run. `indexing.VectorStore.refresh()` re-embeds only
changed docs (hash/mtime vs MANIFEST) — reported in the transparency log.

## Limitations / future work
Local 7B may need the capped API fallback for the hardest critic/edge steps. Techno-functional
grounding is synthetic->synthetic (Layer B); the real-reg anchor + dual-citation mitigate this.
Execution, multi-domain demos, and a multi-lens critic panel are future work.
