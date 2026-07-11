# RegTest-RAG — Technical Concepts & Results (living document)

A plain-language explainer of **what we built and why**, written as we build it — for reviewers
and future contributors. Each concept has: *what it is*, *why we use it*, *how we implemented it*,
and a one-line summary.

> Status: **Slice 1 — Retrieval Foundation** (ingest -> index -> two-stage retrieval). Later slices
> (generation, red-team, evaluation) will be appended to this manual.

---

## 0. The one-sentence story
We built a system that reads a library of real payments regulations and a (fictional) engagement
knowledge base, and can **find the exact passages relevant to any question** with high precision —
the foundation a grounded test-generator stands on. The point is not "search"; it is **grounding**:
later stages may only write what these retrieved passages support.

## 1. Where Slice 1 sits
```
[Slice 1]  knowledge sources -> parse/cleanse -> chunk -> embed -> index -> retrieve + RERANK
[next]     -> generate (reqs, scenarios, cases) -> red-team refine -> evaluate
```
Slice 1 delivers **headline metric #1: reranker uplift** — proof the retrieval is engineered, not a
toy. Two grounding layers are indexed together:
- **Layer A** = real public regulation (eCFR, CFPB, Fed OC4, Federal Register) — the real public corpus.
- **Layer B** = fictional engagement KB ("Project Horizon") — synthetic techno-functional spec.

---

## 2. Concept: Knowledge sources & dual-grounding
**What:** the engine reads whatever folders are listed under `knowledge.sources` in
`config/settings.yaml`; each source has a `track` tag (`regulatory` or `techno-functional`).
**Why:** keeping the corpus as *configuration* (not hard-coded) makes the engine domain-agnostic —
the same code later points at any document repo. The track tag is what lets us hit the locked
**60/40 techno-functional / regulatory** balance and cite *which layer* an answer came from.
**How:** `config.load_settings()` resolves the paths; `ingest.discover_files()` walks each source.
**In short:** "The corpus is an input, not part of the code — that's what makes it reusable and
what protects the data-provenance gate, because Layer A is real public regulation."

## 3. Concept: Document parsing
**What:** turning PDF / HTML / XML / Markdown into plain text.
**Why:** regulations arrive as *messy unstructured* files — multi-column PDFs, HTML wrapped in
navigation, structured XML. A model can't reason over raw bytes; we need clean text first.
**How (`ingest.parse_document`):**
- PDF -> PyMuPDF (`fitz`) page text.
- HTML -> BeautifulSoup, after deleting `script/style/nav/header/footer` boilerplate.
- XML -> BeautifulSoup XML parser (keeps the regulatory text, drops tags).
- MD/TXT -> read directly.
**In short:** "We route by file type and strip boilerplate so only the substantive text reaches
the index."

## 4. Concept: Structural cleansing
**What:** normalising the extracted text.
**Why:** PDFs introduce artefacts — words hyphenated across line breaks ("autho-\nrised"), form
feeds, ragged spacing. Dirty text produces dirty chunks and unreliable retrieval (a known pitfall).
**How (`ingest.clean_text`):** join hyphenated line-breaks, collapse repeated spaces, trim spaces
around newlines, collapse blank-line runs — **while preserving paragraph boundaries**, because the
next step relies on them.
**In short:** "We clean artefacts but deliberately keep paragraph breaks, because those are the
seams we chunk along."

## 5. Concept: SEMANTIC OVERLAPPING CHUNKING
**What:** splitting a document into retrieval-sized pieces ("chunks") that (a) respect meaning
boundaries and (b) overlap slightly.
**Why fixed-size chunking is bad:** cutting every N characters slices sentences and tables in half,
so a chunk can start mid-thought and lose the subject. Retrieval then fetches fragments that look
related but don't actually answer the question — which drives hallucination.
**The two ideas:**
- **Semantic:** we split on *structure* — headings and paragraphs — so each chunk is a coherent unit
  of meaning, and we attach the nearest **heading/section** as metadata (used later for citations).
- **Overlapping:** consecutive chunks share a small tail (here ~200 characters). If a key sentence
  sits on a boundary, it appears in *both* neighbouring chunks, so retrieval can't miss it.
**How (`ingest.split_blocks` + `ingest.chunk_text`):** detect headings, group text into paragraphs,
then greedily pack whole paragraphs up to `max_chars` (1800); when a chunk fills, start the next one
with an overlap tail (cut at a word boundary) of the previous chunk. A single oversized paragraph is
hard-split, still with overlap.
**Analogy:** "Instead of tearing a contract every 2 pages regardless of where, we cut
at section breaks and photocopy the last paragraph onto the top of the next pile — so nothing that
straddles a cut is lost."
**Settings:** `chunking.max_chars=1800`, `overlap_chars=200` in `config/settings.yaml`.

## 6. Concept: Embeddings (vector representations)
**What:** converting each chunk into a list of numbers (a "vector") that captures its meaning.
**Why:** computers compare meaning by comparing vectors. Texts about the same idea land near each
other, so we can find relevant chunks even when the wording differs from the question (semantic, not
keyword, search).
**How (`indexing.Embedder`):** a **bi-encoder**, `BAAI/bge-small-en-v1.5` (runs locally on CPU,
~130 MB, zero cost). We **L2-normalise** the vectors so a dot product equals **cosine similarity**.
"Bi-encoder" = each text is encoded *independently and in advance*, which is what makes search fast.
**In short:** "Embeddings turn meaning into geometry; similar meaning = nearby vectors."

## 7. Concept: Vector store & indexing
**What:** a database that stores vectors and finds nearest neighbours quickly.
**Why:** scanning every chunk for each query doesn't scale; an index (HNSW graph) finds the closest
vectors in roughly log time.
**How (`indexing.VectorStore`):** Chroma persistent collection with cosine space. We store each
chunk's text + metadata (`source`, `track`, `doc_path`, `section`). **Idempotent upsert:** chunk IDs
are deterministic, so re-running updates in place rather than duplicating.
**Embedding-rot / refresh:** `build_index.py` keeps a SHA-1 hash per document; on
re-run it **skips unchanged docs** and re-embeds only changed ones (deleting their stale chunks
first). `--rebuild` forces a full re-embed.
**In short:** "The index refreshes incrementally by file hash, so it stays current without
re-embedding the whole corpus — that's how we handle embedding rot."

## 8. Concept: TWO-STAGE RETRIEVAL with a cross-encoder reranker (mandatory)
**What:** retrieve in two passes — a fast wide net, then a precise re-scoring.
**Why:** the bi-encoder is fast but approximate (it compared the query and chunk *separately*), so
its top hits include "related-but-wrong" passages. A **cross-encoder** reads the *(query, passage)
pair together* and judges true relevance — far more accurate, but too slow to run over everything.
So: **recall many cheaply (top_k=20), then rerank to the best few (rerank_top_n=6).** The design
treats the reranker as mandatory; it is the biggest single lever against retrieval-driven
hallucination.
**How:** `indexing.VectorStore.query` (stage 1) -> `retrieval.Reranker` (`BAAI/bge-reranker-base`,
local) -> `retrieval.TwoStageRetriever` sorts by rerank score and keeps the top-n.
**Bi-encoder vs cross-encoder (the key distinction):** bi-encoder = two texts, two
separate vectors, compare with cosine (fast, approximate). Cross-encoder = one model reads both
texts jointly and outputs a relevance score (slow, precise). We use each where it's strongest.
**In short:** "We cast a wide cheap net with the bi-encoder, then a precise expensive judge — the
cross-encoder — keeps only the genuinely relevant passages."

## 9. Concept: Measuring reranker uplift (headline metric #1)
**What:** proving the reranker actually helps, with a number.
**Why:** the project's central claim is "measured system, not a chatbot" — every claim carries
evidence. A null/negative result is still reported and diagnosed honestly.
**How (`scripts/demo_retrieval.py`):** a small labelled query set (each query has a "gold" expected
source). We compute **Mean Reciprocal Rank (MRR)** — 1/(rank of the correct source) averaged over
queries — for the **vector-only baseline** vs the **reranked** results. Uplift = the difference.
**In short:** "MRR rewards putting the right source first. We report it before and after reranking;
the gap is the reranker's measured contribution."

---

## 9b. Case study: our null result — and what diagnosing it taught us

**What happened.** First measurement (v1, 8 queries): MRR 0.792 with and without the reranker —
**+0% uplift, a null result.**

**How we diagnosed it** (instead of hiding it):
1. **Ceiling effect:** 6 of 8 queries were already rank-1 for the plain bi-encoder — the query set
   was too easy, leaving the reranker no headroom. Lesson: an eval set must be hard enough to
   separate the systems being compared.
2. **The one real miss was a RECALL failure, not a precision failure.** We dumped the full top-20
   for the failed NOC query: the gold chunk never appeared, so the reranker had nothing to lift —
   a reranker can only reorder what stage 1 surfaces. Meanwhile the cross-encoder scored all 20
   irrelevant candidates ~0.000 — **stage 2 was working correctly; stage 1 failed it.**
3. **Root causes found:** (a) v1 chunking packed a Returns table and the NOC section into one
   chunk — the table dominated the embedding and made the NOC content unfindable; (b) corpus
   imbalance (3,141 regulatory vs 12 engagement chunks) let Federal Register boilerplate flood
   13 of 20 recall slots.

**Fixes (v2):**
- Chunking v2: never pack across a section boundary once a chunk has >=400 chars — one topic per
  chunk, so a table can no longer drown its neighbour section.
- Track-filtered recall (the dual-grounding router): retrieval can be restricted to one layer, so
  the small engagement KB is never drowned by the 3,000-chunk regulation corpus.
- Eval set v2: 8 -> 15 queries — originals kept for comparability, plus low-keyword-overlap
  paraphrases (real headroom for the reranker) and track-routed queries.

**Why this mattered:** rigorously investigating the null result produced two concrete
engineering improvements that a "just prompt a chatbot" approach could never surface. Every step
is logged in `docs/transparency_log.md` (tuning log + chunking versions).

**The outcome (v2, measured):** the chunking fix alone lifted the original-8 MRR 0.792 -> 0.917
(+16%) and took the failed NOC query from absent-in-top-20 to rank 1; on the new hard paraphrase
queries the reranker rescued 3 of 4 bi-encoder misses (hit-rate@6: 20% -> 80%). Full numbers in
section 11. The null result was not a dead end — it was the map to both fixes.

---

## 10. How to run Slice 1
From the repo root, using the local venv:
- Build the index over both layers: `.venv\Scripts\python.exe scripts\build_index.py`
- Measure retrieval + reranker uplift: `.venv\Scripts\python.exe scripts\demo_retrieval.py`
- Re-run is incremental; force a full rebuild with `--rebuild`.
Everything runs locally on CPU; first run downloads the two small models (~130 MB embedder +
reranker) into the venv's cache.

## 11. Results (Slice 1) — MEASURED (2026-06-28)

**Corpus indexed:** 29 documents -> **4,881 chunks** (Layer A regs: 17 files -> 4,859 chunks;
Layer B engagement KB: 12 files -> 22 chunks). Build: 1,476 s CPU (one-time; refresh is
incremental by file hash). An earlier build attempt failed on a Windows page-file limit
(WinError 1455) under heavy machine load — recovered when headroom returned; logged as a failed
iteration in `docs/transparency_log.md`.

**Retrieval quality (15-query labelled set, `data/outputs/retrieval_demo.md`):**

| Measurement | Baseline (vector-only) | With cross-encoder rerank |
|---|---|---|
| Overall MRR (15 queries) | 0.689 | **0.702 (+2%)** |
| Hard paraphrase queries (5) — hit-rate@6 | 20% (1/5) | **80% (4/5)** |
| Hard paraphrase queries (5) — MRR | 0.200 | **0.240 (+20% rel.)** |

**Chunking-fix effect isolated (same original 8 queries, v1 vs v2 index):**
MRR **0.792 -> 0.917 (+16%)**; the v1-failed NOC query went from absent-in-top-20 to **rank 1**.

**Track routing (dual-grounding router):** both track-restricted queries hit rank 1.

**The three-sentence summary:**
1. Fixing chunking (one topic per chunk) lifted baseline retrieval +16% on the original set —
   corpus engineering mattered more than any model choice.
2. The reranker's overall uplift looks small (+2%) only because 10/15 queries are already
   rank-1 (ceiling effect); on the hard low-keyword-overlap queries — the ones a lexical or
   naive-vector system fails — it rescued 3 of 4 misses (hit-rate@6: 20% -> 80%).
3. One honest counter-case (an easy query demoted 1 -> 3) and one remaining shared miss are
   logged; both feed the next tuning round.

---

# SLICE 2 — Grounded Generation (writer agents + guardrails)

## 13. Where Slice 2 sits
```
[Slice 1]  sources -> parse -> chunk -> embed -> index -> retrieve + rerank      (DONE, measured)
[Slice 2]  -> guardrails -> blended context -> writer agents:                    (THIS slice)
              functional reqs -> technical reqs -> scenarios -> cases
              (every artifact citation-enforced, reasoning captured)
[next]     -> red-team critique/refine loop -> Ragas/TruLens evaluation
```

## 14. Concept: Local LLM inference (GGUF + quantisation + llama.cpp)
**What:** all generation runs on a local 7-billion-parameter model (Qwen 2.5 7B Instruct) via
llama.cpp — no API, no data leaving the machine, zero cash cost.
**GGUF** is a single-file model format designed for CPU inference. **Quantisation** (ours is
Q4_K_M, ~4-bit) stores the model's weights at reduced precision — the 7B model shrinks from ~15 GB
to ~4.7 GB with a small, acceptable quality loss. llama.cpp **memory-maps** the file, so the OS
pages weights in as needed instead of committing all 4.7 GB upfront.
**In short:** "We trade a little model quality for total data privacy and zero cost — the right
trade for confidential-adjacent domains like banking."

## 15. Concept: Structured output WITHOUT grammar constraints — parse, validate, retry, drop
**The problem:** we need machine-readable JSON, but a local model sometimes wraps JSON in prose or
emits it slightly malformed.
**Our pattern (`generation.py` + `agents.py`):**
1. Prompt demands "JSON ONLY" with the exact shape.
2. `extract_json` parses defensively (whole text -> fenced block -> first-brace-to-last-brace).
3. One RETRY with an explicit corrective message if unparseable.
4. Every item is validated against its **Pydantic schema** (typed contract).
5. Invalid or uncited items are **DROPPED and counted — never silently repaired.** Drop counts
   appear in the run report; a dropped item is visible, a silently mangled one is not.
**In short:** "We treat the model like an unreliable network service: defensive parsing, typed
validation, bounded retries, and visible failure counts."

## 16. Concept: Enforced citations + citation resolution (traceability)
**What:** an artifact without a resolvable citation is discarded — grounding is a hard gate, not
a style preference.
**How:** each generated citation carries a source label and a verbatim quote. `agents.py` resolves
it back to an actual retrieved chunk (quote-substring or source-label match) and stamps the
`chunk_id`. That completes the traceability spine: EPIC -> requirement -> scenario -> case ->
citation -> exact indexed chunk of regulation or spec.
**In short:** "Every test case can be traced to the exact passage of regulation or spec that
justifies it — that's what makes the output auditable, and it's enforced in code, not requested
in a prompt."

## 17. Concept: The 60/40 context blend (dual-grounding router in action)
**What:** each generation call retrieves per layer, then merges: 4 chunks from the engagement KB
(techno-functional) + 2 from the regulation corpus (regulatory).
**Why:** implements the locked 60/40 balance at the retrieval level, and prevents the 4,859-chunk
regulation corpus from drowning the 22-chunk engagement KB (the corpus-imbalance failure we
diagnosed in Slice 1).
**In short:** "Balance isn't a hope — it's enforced structurally in what the model is allowed
to read."

## 18. Concept: Guardrails — deterministic, pre-model, explainable
**What:** three checks run BEFORE any model call: adversarial-pattern detection (prompt-injection
signatures), domain-scope check (payments vocabulary), and abstain-on-low-grounding (if even the
best reranked chunk scores below threshold, the system refuses rather than guesses).
**Why deterministic:** a guardrail that itself uses an LLM can be prompt-injected; string/threshold
checks cannot. Every refusal returns a human-readable reason.
**In short:** "Better no answer than an ungrounded answer — and the refusal explains itself."

## 19. Concept: Reasoning-aware prompting (v0.3.0)
**What:** every writer prompt embeds a 5-step evidence protocol — EXTRACT facts (with sources) ->
GAP-CHECK (ambiguities/contradictions, no assumptions) -> DERIVE only what's supported -> CITE
verbatim -> SELF-CHECK (drop the unsupported). Output carries a `reasoning` field and a `gaps`
list inside the JSON (so strict parsing survives).
**Why the `gaps` field matters:** it surfaces context defects DURING generation — e.g. the seeded
$250k-vs-$200k limit contradiction should appear in `gaps` rather than being silently resolved.
Gaps feed the red-team loop and the lift metric.
**In short:** "The model is instructed to notice what the documents don't say — and we planted
known defects to measure whether it does."

## 20. Results (Slice 2) — MEASURED (first full run, 2026-07-04/05)

**Scope:** "Originator profile migration and validation" | local Qwen 7B, CPU, max 1,200 output
tokens/call | stage-resumable runner (4 stages, ~46 min total inference).

```
Stage                      Kept  Dropped  Gaps  LLM time
functional_requirements      1      0       1     333s
technical_requirements       6      0       3     729s
scenarios (FR-01, TR-01)     2      0       2     281s + 279s
cases (2 scenarios x 3)      6      0       5     667s + 479s
TOTAL                       15      0      11    ~46 min
```

**What worked (evidence in `data/outputs/pipeline_originator_profile_migration_and_validation.*`):**
- **Zero drops:** all 15 artifacts carried citations that resolved to real indexed chunks — the
  enforced-grounding gate never had to reject, because the reasoning-aware prompts complied.
- **Verbatim faithfulness:** e.g. TR-04 reproduced the spec's exact rejection reason
  (`UNAUTH-SEC`); FR-01's citation quote matches the cutover non-negotiable word-for-word.
- **Perfect case-type coverage:** every scenario produced exactly happy + unhappy + edge.
- **`gaps` did real work:** 11 legitimate spec defects surfaced during generation (missing
  validation criteria, missing rollback-test detail, missing consequence definitions...).
- **Edge-case ideation touched the seeded-defect zone:** the edge case for limits pulled the
  $200,000 small-business boundary from `limits_exposure_spec` — the very document seeded to
  contradict the $250,000 default elsewhere.

**Honest limitations (and what they set up):**
1. **Citation layer mix was 18/18 engagement, 0 regulatory.** The 60/40 blend put regulatory
   chunks IN context, but for this techno-functional scope none were relevant enough to cite.
   Lesson: context balance does not guarantee citation balance — the regulatory track needs
   regulatory-flavoured scopes (e.g. Reg E error resolution) and/or track-aware artifact tagging.
   This is the first tuning target of the next slice.
2. **The seeded $250k/$200k contradiction was NOT flagged** — the conflicting documents never
   appeared in the same context window. Exactly why the red-team critic exists as a second,
   dedicated net; the lift measurement will show whether it catches what generation missed.
3. **Breadth is token-bound:** at 1,200 output tokens, stages produced 1-6 items with 1-2 steps
   per case. More tokens = richer artifacts = slower CPU calls. A documented dial, not a defect.
4. **Runtime reality:** ~5-12 min per writer call on shared CPU. The stage-resumable design
   (born from the externally-terminated-runs incident — see transparency log) is what makes this
   workable.

## 21. Design FAQ — generation
- *Why a local 7B model instead of a frontier API?* Privacy (banking-adjacent domain), zero cost,
  reproducibility. The architecture allows a capped API fallback for the hardest steps; we default
  local and measure the quality we get.
- *What happens when the model hallucinates a rule?* Three nets: retrieval-grounded context (it
  only sees real passages), enforced citations (uncited items are dropped in code), and next slice,
  the red-team critic + Ragas groundedness scoring.
- *Why 4+2 context chunks?* The locked 60/40 techno-functional/regulatory balance, enforced at
  retrieval time; also a deliberate fix for the corpus-imbalance failure found in Slice 1.
- *Are your "agents" really agents?* They're one model in five roles within a pipeline — we claim
  agentic behaviour for the critique->refine loop, the retrieval routing, and the guardrails, not
  for the sequential writers. (We state this precisely rather than over-claim.)

## 22. Where each capability is documented
- Stakeholders, UX & guardrails -> section 18 (deterministic guardrails, explainable refusals)
- Parsing & cleansing -> sections 3-4
- Semantic chunking -> section 5 (+ the v2 fix in 9b)
- Vector store & indexing -> section 7
- Two-stage retrieval + cross-encoder reranker -> section 8 (+ measured in 11)
- Generation & orchestration -> sections 14-17, 19 (local LLM, validated JSON, enforced
  citations, blended routing, reasoning-aware prompts)
- Architecture & embedding-rot handling -> section 7 (hash-based refresh) + modular separation
- Evaluation -> sections 9/9b/11 are the first measured results; Ragas/TruLens + judge +
  red-team lift arrive with the next slice

## 23. Design FAQ — retrieval & overall
- *Why not just upload the PDFs to a general-purpose chatbot?* Context limits can't hold the
  corpus; and we add a tuned reranker, enforced citations, and measured hallucination — none of
  which an off-the-shelf chatbot exposes.
- *Why semantic over fixed-size chunking?* Fixed-size cuts sentences and loses context, causing
  related-but-wrong retrieval; semantic+overlap preserves meaning units and boundary context.
- *Why a cross-encoder if the bi-encoder already retrieves?* The bi-encoder is fast but approximate;
  the cross-encoder reads the pair jointly for precision. We measure the uplift.
- *How do you keep the index fresh?* Per-document hashing re-embeds only changed files.
- *What stops it hallucinating?* Better retrieval (rerank) + enforced citations + (later) Ragas
  groundedness scoring and a red-team refine loop.

---
*Living document — Slice 1. Append generation, red-team, and evaluation sections as those slices land.*
