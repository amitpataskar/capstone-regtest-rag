# Transparency Log (prompt evolution, failed iterations, safeguards)

Append an entry whenever prompts, chunking, retrieval, or guardrails change.
Keep the why, not just the what.

## Prompt versions
| Version | Date | Change | Reason | Observed effect |
|---|---|---|---|---|
| v0.1.0 | 2026-06-27 | Initial scenario/case/judge prompts | baseline | superseded same day |
| v0.2.0 | 2026-06-27 | Full writer-role set (functional/technical reqs, scenarios, cases, data) + red-team critic + refine prompts | pipeline redesigned to multi-agent generate->critique->refine | superseded by v0.3.0 before first run |
| v0.3.0 | 2026-06-27 | Reasoning-aware rewrite: shared 5-step evidence protocol (EXTRACT -> GAP-CHECK -> DERIVE -> CITE -> SELF-CHECK); leading `reasoning` field + `gaps` list in every output; critic reasons per-lens with evidence; refine names root cause first | force evidence-first reasoning to cut hallucination; surface context contradictions during generation (feeds red-team lift metric); keep reasoning inside the JSON so strict-schema parsing survives | First run (2026-07-04/05): `gaps` surfaced 11 genuine defects but NOT the seeded $250k/$200k conflict (documents never co-occurred in context) — deferred to the red-team net |
| v0.4.0 | 2026-07-18 | Added JUDGE_PROMPT (blind groundedness judge: claims -> supported/unsupported -> verdict + 0..1 score). Writers/critic/refine unchanged. | evaluation needs a scorer that is INDEPENDENT of the critic: the judge sees only the artifact + its cited evidence, never critic scores, so judge-measured lift corroborates critic-measured lift | TBD after first eval run |

## Failed / rejected iterations
| Date | What was tried | Why it failed | What replaced it |
|---|---|---|---|
| 2026-06-27 | First index build (`build_index.py`) loading BGE embedder via PyTorch | `OSError [WinError 1455]: paging file too small` — Windows commit-limit exhaustion; machine near memory limit under a concurrent production workload. Code was correct; environment/resource failure. | Paused rather than hammer a production box. Re-ran later when commit headroom recovered (12.6 GB free); ONNX backend held in reserve as the low-memory fallback. |
| 2026-06-27 | Free-form chain-of-thought considered for reasoning-aware prompts | Free text before the JSON breaks strict-schema (grammar-constrained) parsing | Leading `reasoning` field + `gaps` list INSIDE the JSON — single call, schema stays valid, reasoning captured for this log |
| 2026-06-28 | `pip install llama-cpp-python==0.3.19` from PyPI into the venv | Source build failed — no prebuilt PyPI wheel for CPython 3.13 on Windows and no local C++ toolchain. (Secondary lesson: piping pip through `tail` masked the failure exit code — the install "succeeded" with exit 0 until import failed.) | Installed the maintainer's prebuilt CPU wheel via `--extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu --only-binary :all:`; instruction added to requirements.txt for clean-machine reproducibility |
| 2026-07-04/05 | Monolithic 6-call generation pipeline as ONE long background process (~35-45 min CPU) | Runs were externally terminated at the heavy-inference phase on the shared machine (terminator not identified: not the user, not memory pressure — some runs survived, others died at the same point). A monolithic run loses ALL progress on any kill. | Redesigned the runner to be **stage-resumable**: each stage (freqs / treqs / scenarios / cases) is its own short process that persists state to `pipeline_<slug>.json`; any killed stage is simply re-run, completed work is never lost. Also a better design generally: short CPU bursts on a shared machine + free crash recovery. |

## Guardrail / safeguard reflections
| Date | Risk observed | Mitigation | Residual risk |
|---|---|---|---|
| _tbd_ | | | |

## Retrieval tuning log
| Date | top_k | rerank_top_n | reranker uplift vs cosine | note |
|---|---|---|---|---|
| 2026-06-28 | 20 | 6 | **+0.000 (NULL RESULT)** on v1 8-query set (MRR 0.792 -> 0.792) | Diagnosis: (a) ceiling effect — 6/8 queries already rank-1 for the bi-encoder, no headroom; (b) the one real miss (NOC timing) was a **stage-1 RECALL failure** — gold chunk absent from top-20, so the reranker had nothing to lift. Root causes: v1 chunking packed the Returns table + NOC section into one chunk (table dominated the embedding); corpus imbalance (3,141 regulatory vs 12 engagement chunks) let Federal Register boilerplate flood recall (13/20 slots). Cross-encoder itself behaved correctly: scored all 20 irrelevant candidates ~0.000. |
| 2026-06-28 | 20 | 6 | **v2 measured.** Overall MRR 0.689 -> 0.702 (+2%). On the 5 HARD paraphrase queries: hit-rate@6 20% -> 80% (reranker rescued 3 of 4 bi-encoder misses); hard-query MRR 0.200 -> 0.240 (+20% rel). | Fixes applied: (1) v2 chunking — never pack across a section boundary once a chunk has >=400 chars (index 3,153 -> 4,881 chunks; engagement 12 -> 22); (2) track-filtered recall (dual-grounding router); (3) eval set 8 -> 15. **Chunking-fix effect isolated on the original 8 queries: MRR 0.792 (v1) -> 0.917 (v2), +16%; the v1-failed NOC query went from absent-in-top-20 to rank 1.** Track-routed queries: both rank 1. Honest counter-case: reranker demoted one easy query rank 1 -> 3. Interpretation: overall uplift is ceiling-limited (10/15 queries already rank-1); the reranker's value concentrates exactly where it should — low-keyword-overlap queries the bi-encoder cannot match lexically. |

## Chunking versions
| Version | Date | Strategy | Why |
|---|---|---|---|
| v1 | 2026-06-27 | Semantic overlapping: pack whole paragraphs to 1800 chars, 200-char overlap tail; packing could cross heading boundaries | baseline |
| v2 | 2026-06-28 | v1 + hard break at section boundaries (min 400 chars per chunk; no overlap carried across a topic break) | v1 diluted multi-topic docs: Returns table drowned the NOC section in one embedding -> recall failure found in the null-result investigation |
