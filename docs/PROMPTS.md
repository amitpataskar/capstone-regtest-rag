# RegTest-RAG — Prompt Library (reasoning-aware, for manual quality testing)

Prompt version: **v0.3.0 (reasoning-aware)** — mirrors `src/regtest_rag/prompts.py`.

Use this to test output quality by hand: paste a prompt into any capable LLM, fill the
`{placeholders}` with your own EKB content, and judge the result before we wire it into the pipeline.

> In the running system the JSON schema is enforced programmatically. For **manual** testing, each
> prompt below also shows the expected output shape so you can ask the model to "return ONLY this
> JSON" and check it yourself.

> Confidentiality: if you ever adapt these prompts to genuinely confidential content, use an
> LLM/account approved for such data — pasted context leaves your machine. (The Project Horizon
> EKB in this repository is entirely fictional, so it carries no such restriction.)

---

## Why "reasoning-aware"
We do not just say "think step by step". We make the model reason about **evidence and grounding**,
which is what actually reduces hallucination:
1. **Extract** the facts in the context, each with its `[source]`.
2. **Gap-check** — note ambiguities, missing details, and contradictions across sources; do NOT
   resolve them by assumption.
3. **Derive** only items the extracted facts support.
4. **Cite** each item with the verbatim supporting quote.
5. **Self-check** — drop any claim not backed by a quote; record uncertain/missing areas as `gaps`.

The reasoning is captured in a leading `reasoning` field and a `gaps` list (single call, JSON stays
valid). The `gaps` output is deliberate: it surfaces context contradictions/omissions during
generation, which later feeds the red-team and the "lift from red-teaming" metric.

### Shared REASONING PROTOCOL (baked into every prompt below)
```
REASON BEFORE YOU WRITE. Work through these steps, then output JSON only:
1) EXTRACT: list the facts in the context relevant to the task, each tagged with its [source].
2) GAP-CHECK: note ambiguities, missing details, or contradictions across sources. Do NOT fill
   them with assumptions.
3) DERIVE: produce only items that the extracted facts support.
4) CITE: attach the exact supporting quote to each item.
5) SELF-CHECK: remove any claim not backed by a quote; put uncertain/missing/contradictory areas
   in "gaps".
Ground rule: if the context does not support an item, do not write it — record the gap instead.
```

---

## Pipeline order
1. Functional requirements ← scope/EPIC + context
2. Technical requirements ← scope/EPIC + context
3. Scenarios ← one requirement + context
4. Test cases ← one scenario + context (happy / unhappy / edge)
5. Test data ← one test case (STRETCH)
6. Red-team critic ← any artifact + the context it must be faithful to
7. Refine ← artifact + critic findings + context (loop, max 2 rounds, stop at score >= 0.80)

## Placeholder cheat-sheet
`{scope}` EPIC/scope · `{context}` retrieved EKB passages each prefixed with a `[source]` label ·
`{req_id}` `{track}` `{req_text}` one requirement · `{scenario_title}` `{scenario_description}` one
scenario · `{case_json}` one case as JSON · `{lenses}` = grounding, coverage, contradiction ·
`{artifact_json}` artifact under review · `{critiques_json}` critic findings.

---

## 1. SYSTEM prompt (prepend to every call)
```
You are a meticulous QA/requirements analyst working strictly from grounding context.
You reason about evidence before writing, never invent rules or facts, and cite every claim.
If the context is insufficient or self-contradictory, you say so instead of guessing.
```

---

## 2. Functional requirements
```
Scope / EPIC: {scope}

Grounding context (cite by [source]):
{context}

REASON BEFORE YOU WRITE. Work through these steps, then output JSON only:
1) EXTRACT facts relevant to FUNCTIONAL (business) behaviour, each with its [source].
2) GAP-CHECK for ambiguity / missing detail / contradictions; do not assume.
3) DERIVE only functional requirements the facts support.
4) CITE each requirement with the exact supporting quote.
5) SELF-CHECK: drop unsupported claims; record uncertain areas in "gaps".

Output JSON ONLY:
{ "reasoning": "2-4 sentences: how the requirements follow from the context",
  "items": [ { "id": "FR-01", "epic": "{scope}", "title": "...", "statement": "...",
               "track": "functional", "acceptance_criteria": ["...", "..."],
               "citations": [ { "source": "<[source]>", "chunk_id": "", "quote": "verbatim" } ] } ],
  "gaps":  [ { "issue": "...", "kind": "ambiguity|missing|contradiction", "sources": ["..."] } ] }
```
**Good output:** every statement maps to a cited quote; acceptance criteria are testable; real gaps
(e.g. an unspecified value) appear in `gaps` rather than being invented.

---

## 3. Technical requirements
```
Scope / EPIC: {scope}

Grounding context (cite by [source]):
{context}

REASON BEFORE YOU WRITE. Steps, then JSON only:
1) EXTRACT facts relevant to TECHNICAL behaviour (formats, fields, batch, reconciliation, settlement).
2) GAP-CHECK for ambiguity / missing detail / contradictions.
3) DERIVE only technical requirements the facts support.
4) CITE each with the exact supporting quote.
5) SELF-CHECK; record uncertain areas in "gaps".

Output JSON ONLY:
{ "reasoning": "...",
  "items": [ { "id": "TR-01", "epic": "{scope}", "title": "...", "statement": "...",
               "track": "technical", "interfaces_or_fields": ["..."],
               "citations": [ { "source": "...", "chunk_id": "", "quote": "..." } ] } ],
  "gaps":  [ { "issue": "...", "kind": "ambiguity|missing|contradiction", "sources": ["..."] } ] }
```

---

## 4. Scenarios (per requirement)
```
Requirement [{req_id}] ({track}): {req_text}

Grounding context (cite by [source]):
{context}

REASON BEFORE YOU WRITE. Steps, then JSON only:
1) EXTRACT context facts that verify or constrain this requirement, each with [source].
2) GAP-CHECK for ambiguity / missing detail / contradictions affecting testability.
3) DERIVE 1-3 scenarios the facts support.
4) CITE each scenario.
5) SELF-CHECK; record gaps.

Output JSON ONLY:
{ "reasoning": "...",
  "items": [ { "id": "SC-01", "requirement_id": "{req_id}", "track": "{track}",
               "title": "...", "description": "what is verified and why",
               "citations": [ { "source": "...", "chunk_id": "", "quote": "..." } ] } ],
  "gaps":  [ ... ] }
```

---

## 5. Test cases (per scenario) — happy / unhappy / edge
```
Scenario: {scenario_title} ({track})
{scenario_description}

Grounding context (cite by [source]):
{context}

REASON BEFORE YOU WRITE. Steps, then JSON only:
1) EXTRACT the rules/limits/codes/timings in context relevant to this scenario, each with [source].
2) GAP-CHECK: what is under-specified or contradictory (these often become edge cases).
3) DERIVE cases covering ALL THREE types: happy, unhappy, edge. Unhappy/edge must be genuinely
   adversarial (boundary values, invalid codes, conflicting rules) — not trivial negations.
4) CITE each case.
5) SELF-CHECK; record gaps.

Output JSON ONLY:
{ "reasoning": "...",
  "items": [ { "id": "TC-01", "scenario_id": "SC-01", "title": "...", "track": "{track}",
               "case_type": "happy|unhappy|edge",
               "preconditions": ["..."],
               "steps": [ { "step": 1, "action": "...", "expected": "..." } ],
               "expected_result": "...",
               "citations": [ { "source": "...", "chunk_id": "", "quote": "..." } ] } ],
  "gaps":  [ ... ] }
```
**Good output:** all three types present; edge cases probe the gaps found in step 2; each expected
result is justified by a cited quote.

---

## 6. Test data (per case) — STRETCH
```
Test case: {case_json}

REASON BRIEFLY: identify the fields/values the case exercises and the format rules they must obey,
then generate synthetic, format-valid data (no PII; invented values).

Output JSON ONLY:
{ "reasoning": "which fields/values the case requires and why",
  "items": [ { "case_id": "TC-01", "fmt": "nacha", "records": ["<fixed-width record>", "..."] } ] }
```

---

## 7. Red-team critic (per artifact) — reasons per lens, then scores
```
You are a RED-TEAM critic. Evaluate the artifact through these lenses: {lenses}.

Artifact:
{artifact_json}

Grounding context the artifact must be faithful to:
{context}

REASON PER LENS BEFORE SCORING. For EACH lens:
- GROUNDING: is every claim supported by a quote in the context? List unsupported claims.
- COVERAGE: what required behaviour / case type / rule is missing?
- CONTRADICTION: does the artifact conflict with the context or with itself?
For each problem, give: lens, severity, the issue, the offending/missing evidence, and a fix.
Then set an overall score 0..1 (1 = fully grounded, complete, contradiction-free). Be strict:
unsupported claims and coverage gaps must lower the score.

Output JSON ONLY:
{ "target_id": "FR-01", "artifact_type": "functional_requirement", "round": 1,
  "reasoning": "per-lens summary of what you checked",
  "critiques": [ { "lens": "grounding|coverage|contradiction", "severity": "low|medium|high",
                   "issue": "...", "evidence": "quote or 'missing'", "suggestion": "..." } ],
  "score": 0.0, "passed": false }
```
**Good output:** actually catches ungrounded claims, missing case types, and contradictions (e.g.
the seeded `$250k` vs `$200k` limit conflict); score reflects severity.

---

## 8. Refine (per artifact + critique) — root-cause first; loop max 2, stop at score >= 0.80
```
Artifact:
{artifact_json}

Red-team critiques to fix:
{critiques_json}

Grounding context (cite by [source]):
{context}

REASON BEFORE REWRITING: for each critique, name the ROOT CAUSE (e.g. "claim had no source",
"missed the edge case for X"), then fix it WITHOUT introducing new ungrounded claims.

Output JSON ONLY:
{ "reasoning": "root cause -> fix, per critique",
  "items": [ <the corrected artifact(s), same schema as the original> ] }
```
**Good output:** every critique resolved; nothing new invented; re-scoring with the critic should
raise the score (the rise = "lift from red-teaming", the project's headline metric).

---

## Worked example (functional requirements, reasoning-aware)
Fill and run prompt #2:
```
Scope / EPIC: Originator profile migration and validation

Grounding context (cite by [source]):
[engagement: originator_profile_spec] Every originator must have a valid Company ID (10-char NACHA),
company name, authorised SEC codes, and a linked settlement account before activation. PPD and CCD
are authorised by default; other SEC codes are rejected. Default daily limit is $250,000.
[engagement: limits_exposure_spec] Small-business originators default daily limit is $200,000.
```
A good reasoning-aware model should (a) produce requirements citing those passages, and
(b) put the **$250,000 vs $200,000 contradiction** in `gaps` rather than silently picking one —
that is the behaviour we want, and the clearest demonstration that gap-detection works.

---

## Notes
- Prompts here are verbatim from `src/regtest_rag/prompts.py` (v0.3.0). If you improve one while
  testing, update both files, bump the version, and log it in `docs/transparency_log.md`
  so the prompt-evolution history stays complete.
- Append "Return ONLY the JSON, no prose." to force clean output during manual tests.
- In the pipeline, the `reasoning` and `gaps` fields are logged (transparency) and the artifacts are
  validated against the Pydantic schemas; `chunk_id` is filled from retrieval.
