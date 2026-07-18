# PROMPT FOR CLAUDE COWORK — paste everything below this line

Create a PowerPoint file named exactly `executive_presentation.pptx`.

## What this is
The executive presentation for my Generative-AI capstone final submission (upGrad "Bring Your
Own Capstone" program). Audience: program evaluators reviewing it like a business/executive
briefing — senior banking stakeholders, not engineers. It accompanies a technical report and a
GitHub repository, so it must SELL the outcome and the evidence, not explain implementation.

## Hard rules (read first)
1. NEVER mention Claude, Anthropic, ChatGPT, OpenAI, Copilot, or any AI assistant/tool as having
   helped build the project or this deck — not in slide text, speaker notes, alt text, or
   document metadata. Set the document Author property to "Amit Pataskar" and Title to
   "RegTest-RAG — Executive Presentation". This is a submission-integrity requirement.
2. The project's own use of AI (the local Qwen LLM, embeddings, reranker) IS the subject matter —
   talk about those freely.
3. Do not invent numbers. Use only the measured results given below. Where a final metric is
   still pending, render the placeholder text exactly as given (e.g. "Final run in progress")
   in an obviously-editable way — I will update those slides after the final evaluation run.
4. British/Indian English (licence, behaviour, organised). Professional corporate design, no
   clip-art, no stock-photo filler. One idea per slide. 12 slides maximum.

## The project (all context)

**Name:** RegTest-RAG
**One-liner:** An agentic RAG engine that reads real US payments regulations and generates
regulation-grounded, hallucination-measured test suites for bank ACH-platform migrations.
**Author:** Amit Pataskar. **Repo:** https://github.com/amitpataskar/capstone-regtest-rag

**Business problem:** When banks merge or replace an ACH payments platform, every migrated
behaviour must be tested against dense, frequently-updated payments regulation (Reg E, Fed
Operating Circular 4, Federal Register ACH rules) AND the bank's own migration specifications.
Today analysts read all of this by hand and hand-write test cases — weeks of effort, inconsistent
coverage, and weakest exactly on the regulatory edge cases that cause conversion failures and
compliance findings.

**The solution:** point the engine at a scope (e.g. "Originator profile migration and
validation") and it retrieves the exact relevant passages from two knowledge layers, then
generates a traceable chain: functional requirements → technical requirements → test scenarios →
test cases (happy / unhappy / edge) — where EVERY artifact must cite the exact source passage
that justifies it. Uncited output is rejected by code, not by reviewer vigilance. A red-team
critic then attacks each artifact (grounding, coverage, contradiction) and a bounded refine loop
fixes what it finds. Hallucination is measured, not assumed.

**Why GenAI at all (and why not "just a chatbot"):** interpreting messy regulatory prose into
business-contextual test conditions is unstructured reasoning — not a deterministic transform.
But a plain chatbot can't hold the corpus, cites nothing, and its error rate is unknown. The
value is the ENGINEERED system around the model: grounding, enforced citations, measurement.

**Two knowledge layers (dual-grounding):**
- Layer A — real public regulation: 17 files — eCFR (Reg E/CC/J/DD XML), CFPB Reg E + official
  interpretations, Fed Operating Circular 4, 8 Federal Register ACH notices. Public domain.
- Layer B — "Project Horizon": a fictional bank-merger engagement knowledge base (12 synthetic
  documents authored for the project, with deliberately seeded defects for evaluation). No real
  client data anywhere.

**Architecture in one line:** parse → cleanse → semantic overlapping chunking → local embeddings
(BGE) → Chroma vector index → two-stage retrieval (vector recall top-20, then a mandatory
cross-encoder reranker keeps the best 6) → deterministic guardrails → grounded generation on a
LOCAL Qwen 2.5 7B model (no data leaves the machine, zero API cost) → red-team critique →
refine loop → evaluation (Ragas/TruLens + LLM-judge + human-reviewed subset).

**Measured results so far (cite these exactly):**
- Corpus: 29 documents → 4,881 indexed chunks.
- Chunking engineering alone (one topic per chunk) lifted retrieval MRR 0.792 → 0.917 (+16%) on
  the baseline query set — corpus engineering beat any model choice.
- The cross-encoder reranker rescued 3 of 4 hard-paraphrase retrieval misses: hit-rate@6 went
  20% → 80% on the hard queries. (Overall MRR 0.689 → 0.702 — small because 10/15 queries were
  already rank-1; the honest ceiling-effect explanation is a credibility point, use it.)
- A first null result (+0% uplift) was diagnosed rather than hidden: root causes found (chunking
  defect + corpus imbalance), both fixed and re-measured. This rigour story is a feature.
- Full generation run: 15 artifacts (1 functional req, 6 technical reqs, 2 scenarios, 6 test
  cases with perfect happy/unhappy/edge coverage), ZERO artifacts dropped by the citation gate,
  100% of citations resolved to real indexed passages, and 11 genuine specification gaps
  surfaced as a by-product. ~46 minutes of local CPU inference.
- PENDING (placeholders): red-team lift (groundedness/hallucination before vs after the critique
  loop — the headline metric), Ragas faithfulness/relevance scores, traceability accuracy vs the
  90% target, hallucination rate vs the ≤5% target. Placeholder text: "Final evaluation run in
  progress — updated before viva".

**Business impact framing:** weeks of manual test design → hours; every test carries an
auditable regulation citation (a compliance officer can verify any test in seconds); coverage of
edge cases is systematic, not analyst-dependent; the engine is domain-agnostic — point it at any
regulated migration (cards, securities, KYC) by swapping the document folders; zero cash cost
and full data privacy (everything runs locally — relevant for confidential banking work).

**Honest limitations (include one slide; honesty is a differentiator):** first run's citations
all came from the engagement layer (regulatory-scope tuning is in progress); the seeded
$250k/$200k spec contradiction was not caught by generation alone — catching it is the red-team
stage's job and exactly why that stage exists; local CPU inference is slow (~5–12 min per
generation call); output breadth is capped by output-token budget (a dial, not a defect).

## Suggested slide flow (adapt if you can do better)
1. Title — project name, one-liner, author, program.
2. The business problem (cost of manual regulatory test design; what goes wrong today).
3. The idea — regulation-grounded test generation with enforced, auditable citations.
4. Why this needs engineered GenAI, not a chatbot (grounding / citations / measurement).
5. How it works — the pipeline as a simple diagram (use clean shapes, not code).
6. Evidence 1 — retrieval engineering works (the +16% and 20%→80% numbers; the honest null-result
   diagnosis as a rigour credential).
7. Evidence 2 — grounded generation works (15/15 cited artifacts, 0 dropped, 11 gaps found).
8. Evidence 3 — the headline: self-correction and measured hallucination (placeholders clearly
   marked "Final evaluation run in progress").
9. Business impact & ROI (weeks→hours, auditability, reusability across domains).
10. Limitations — honest boundaries and what each one taught us.
11. Roadmap — red-team lift finalisation, evaluation scores, demo UI, stretch: synthetic NACHA
    data + execution simulator.
12. Close — repository link, headline numbers recap, one-sentence takeaway.

Speaker notes: 2-4 sentences per slide, written in my voice ("we built", "we measured"), no
tool mentions. Keep slide text terse — numbers big, sentences short; the notes carry the story.
