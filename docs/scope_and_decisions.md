# RegTest-RAG — Scope & Decisions Log

## LOCKED decisions
1. **Dual-grounding.** Layer A real public regulation (the real corpus) + Layer B fictional
   engagement KB (synthetic SUT spec; not claimed as the real corpus).
2. **Balance 60/40** toward techno-functional vs regulatory.
3. **Domain-agnostic engine.** Point it at any knowledge sources (config). Committed/evaluated
   instance = ACH migration; a 2nd corpus is an optional agnosticism demo.
4. **Requirements generated live by agents** (functional + technical) — SUPERSEDES the earlier
   "backlog as prep step" decision. config/project_horizon.yaml requirements become an optional
   gold reference for evaluation, not the live source.
5. **Multi-agent generate -> red-team -> refine pipeline.** Writer agents = one LLM, role-prompted.
6. **Red-team critic:** single critic, multi-lens (grounding, coverage, contradiction). Multi-lens
   panel is a stretch.
7. **Refinement:** max 2 rounds, threshold-gated (stop at score >= 0.80).
8. **Execution = stretch** (deterministic NACHA simulator + seeded-defect detection).
9. **Headline metric: lift from red-teaming** (groundedness/hallucination/coverage before vs after).

## Test taxonomy (delivers 60/40)
- Regulatory (~40%) grounded in Layer A; Techno-functional (~60%) grounded in Layer B, split into
  functional (business behaviour) and technical (system/integration). Every test tagged + cited.

## Traceability spine
EPIC/scope -> (generated) functional + technical requirements -> scenarios -> cases -> data ->
citations (reg clause and/or engagement spec) -> critique/refine history -> eval.

## Cross-track requirements
Allowed (e.g. a Returns requirement spawns a functional routing test AND a Reg E timing test);
balance accounting is by test tag, not by requirement.

## SCOPE TIGHTENING (locked 2026-06-27) — depth over breadth, "clearly not a chatbot"
Rationale: the surface concept (generate tests from docs) is approximated by public GenAI tools.
The project's value comes from engineering + measurement, NOT raw output. Concentrate depth on
the measured core; demote breadth to clearly-labelled stretch so the "this is a system, not a
chatbot" signal is unmistakable.

CORE (the measured spine — every item must be rigorous and MEASURED):
- Corpus engineering: parse/cleanse messy docs -> semantic overlapping chunking -> embeddings ->
  Chroma. Layer A real regs = the committed real corpus; Layer B engagement KB = techno-functional
  grounding (synthetic SUT spec).
- Two-stage retrieval + cross-encoder reranker, with MEASURED uplift vs naive cosine.
- Grounded generation with ENFORCED citations: functional reqs -> technical reqs -> scenarios ->
  test cases (the traceability spine + the 60/40 balance).
- Red-team critique -> refine loop with MEASURED lift (groundedness/hallucination/coverage,
  before vs after) = THE HEADLINE.
- Evaluation: Ragas/TruLens + LLM-judge calibrated to a human-reviewed subset + traceability
  accuracy.
- Guardrails (out-of-scope / adversarial / abstain-on-low-grounding).
- Engineering rigor: modular, reproducible, local models, index refresh.

STRETCH (clearly labelled; only after the core is rigorous and time remains):
- Test DATA generation + execution vs the deterministic NACHA simulator + seeded-defect detection.
- Domain-agnostic demo on a 2nd corpus (engine is agnostic by design; demoed, not a core claim).
- Multi-lens red-team panel (beyond the single multi-lens critic).

THREE HEADLINE MEASURED RESULTS (the results this project stands on, not "it writes tests"):
1. Reranker uplift vs naive cosine.
2. Groundedness / hallucination scores (Ragas/TruLens + human-calibrated judge).
3. Lift from red-teaming (before vs after).

Agentic justification (honest): the agentic behaviour rests on the critique->refine loop, retrieval
routing across the two corpora, and guardrails — NOT on the sequential writer stages (those are a
grounded generation pipeline). We state this precisely and do not over-claim "agents".

## Next content step
Author/generate the Layer B engagement KB (~10-12 docs) under data/knowledge/engagement/.

---
*Updated 2026-06-27. Layer B and all Project Horizon entities are fictional. Layer A is real public regulation.*
