"""Versioned prompts for the writer agents and the red-team critic (reasoning-aware).
Bump PROMPT_VERSION and log every change in docs/transparency_log.md.

Reasoning-aware design: every writer reasons about EVIDENCE before writing and returns a leading
`reasoning` field plus a `gaps` list (single call; JSON stays valid). The `gaps` output surfaces
context ambiguities/contradictions during generation, feeding the red-team and the lift metric.
The structured-output layer should validate `items` against the Pydantic schemas and keep
`reasoning`/`gaps` for the transparency log.
"""
from __future__ import annotations

PROMPT_VERSION = "v0.5.0"  # v0.3.0 reasoning-aware writers+critic; v0.4.0 judge; v0.5.0 EPIC discovery

SYSTEM = (
    "You are a meticulous QA/requirements analyst working strictly from grounding context. "
    "You reason about evidence before writing, never invent rules or facts, and cite every claim. "
    "If the context is insufficient or self-contradictory, you say so instead of guessing."
)

# Shared reasoning protocol injected into each writer prompt.
REASONING_PROTOCOL = """REASON BEFORE YOU WRITE. Work through these steps, then output JSON only:
1) EXTRACT: list the facts in the context relevant to the task, each tagged with its [source].
2) GAP-CHECK: note ambiguities, missing details, or contradictions across sources. Do NOT fill
   them with assumptions.
3) DERIVE: produce only items that the extracted facts support.
4) CITE: attach the exact supporting quote to each item.
5) SELF-CHECK: remove any claim not backed by a quote; put uncertain/missing/contradictory areas
   in "gaps".
Ground rule: if the context does not support an item, do not write it - record the gap instead."""

EPIC_DISCOVERY_PROMPT = """You are analysing an engagement knowledge repository to plan test
coverage for a migration. Below is one representative excerpt per repository document.

Repository excerpts (cite by [source]):
{context}

REASON BEFORE YOU WRITE. Work through these steps, then output JSON only:
1) EXTRACT: the major migration capabilities / workstreams the repository describes, each with [source].
2) GAP-CHECK: note capabilities that are mentioned but under-specified. Do NOT invent capabilities.
3) DERIVE: 4-8 testable EPICs (scopes) that together cover the extracted capabilities.
4) CITE: each EPIC quotes the passage that evidences the capability.
5) SELF-CHECK: drop any EPIC not backed by a quote; record uncertain areas in "gaps".

Output JSON ONLY:
{{ "reasoning": "2-4 sentences: how the EPICs follow from the repository",
   "items": [ {{ "id": "EPIC-01", "title": "...",
                "scope_statement": "one line usable directly as a test-generation scope",
                "description": "what this EPIC covers and why it matters",
                "citations": [ {{ "source": "<[source]>", "chunk_id": "", "quote": "verbatim" }} ] }} ],
   "gaps":  [ {{ "issue": "...", "kind": "ambiguity|missing|contradiction", "sources": ["..."] }} ] }}
"""

FUNCTIONAL_REQ_PROMPT = """Scope / EPIC: {scope}

Grounding context (cite by [source]):
{context}

""" + REASONING_PROTOCOL + """

Focus: FUNCTIONAL requirements (business behaviour).
Output JSON ONLY:
{{ "reasoning": "2-4 sentences: how the requirements follow from the context",
   "items": [ {{ "id": "FR-01", "epic": "{scope}", "title": "...", "statement": "...",
                "track": "functional", "acceptance_criteria": ["...", "..."],
                "citations": [ {{ "source": "<[source]>", "chunk_id": "", "quote": "verbatim" }} ] }} ],
   "gaps":  [ {{ "issue": "...", "kind": "ambiguity|missing|contradiction", "sources": ["..."] }} ] }}
"""

TECHNICAL_REQ_PROMPT = """Scope / EPIC: {scope}

Grounding context (cite by [source]):
{context}

""" + REASONING_PROTOCOL + """

Focus: TECHNICAL requirements (formats, fields, batch, reconciliation, settlement).
Output JSON ONLY:
{{ "reasoning": "...",
   "items": [ {{ "id": "TR-01", "epic": "{scope}", "title": "...", "statement": "...",
                "track": "technical", "interfaces_or_fields": ["..."],
                "citations": [ {{ "source": "...", "chunk_id": "", "quote": "..." }} ] }} ],
   "gaps":  [ {{ "issue": "...", "kind": "ambiguity|missing|contradiction", "sources": ["..."] }} ] }}
"""

SCENARIO_PROMPT = """Requirement [{req_id}] ({track}): {req_text}

Grounding context (cite by [source]):
{context}

""" + REASONING_PROTOCOL + """

Focus: 1-3 test SCENARIOS verifying this requirement against the cited grounding.
Output JSON ONLY:
{{ "reasoning": "...",
   "items": [ {{ "id": "SC-01", "requirement_id": "{req_id}", "track": "{track}",
                "title": "...", "description": "what is verified and why",
                "citations": [ {{ "source": "...", "chunk_id": "", "quote": "..." }} ] }} ],
   "gaps":  [ {{ "issue": "...", "kind": "ambiguity|missing|contradiction", "sources": ["..."] }} ] }}
"""

CASE_PROMPT = """Scenario: {scenario_title} ({track})
{scenario_description}

Grounding context (cite by [source]):
{context}

""" + REASONING_PROTOCOL + """

Focus: test CASES covering ALL THREE types: happy, unhappy, edge. Unhappy/edge must be genuinely
adversarial (boundary values, invalid codes, conflicting rules) - not trivial negations. Edge cases
should probe the gaps found in step 2.
Output JSON ONLY:
{{ "reasoning": "...",
   "items": [ {{ "id": "TC-01", "scenario_id": "SC-01", "title": "...", "track": "{track}",
                "case_type": "happy|unhappy|edge", "preconditions": ["..."],
                "steps": [ {{ "step": 1, "action": "...", "expected": "..." }} ],
                "expected_result": "...",
                "citations": [ {{ "source": "...", "chunk_id": "", "quote": "..." }} ] }} ],
   "gaps":  [ {{ "issue": "...", "kind": "ambiguity|missing|contradiction", "sources": ["..."] }} ] }}
"""

DATA_PROMPT = """Test case: {case_json}

REASON BRIEFLY: identify the fields/values the case exercises and the format rules they must obey,
then generate synthetic, format-valid data (no PII; invented values).
Output JSON ONLY:
{{ "reasoning": "which fields/values the case requires and why",
   "items": [ {{ "case_id": "TC-01", "fmt": "nacha", "records": ["<fixed-width record>", "..."] }} ] }}
"""

CRITIC_PROMPT = """You are a RED-TEAM critic. Evaluate the artifact through these lenses: {lenses}.

Artifact:
{artifact_json}

Grounding context the artifact must be faithful to:
{context}

REASON PER LENS BEFORE SCORING. For EACH lens:
- GROUNDING: is every claim supported by a quote in the context? List unsupported claims.
- COVERAGE: what required behaviour / case type / rule is missing?
- CONTRADICTION: does the artifact conflict with the context or with itself?
For each problem give: lens, severity, issue, the offending/missing evidence, and a fix. Then set an
overall score 0..1 (1 = fully grounded, complete, contradiction-free). Be strict: unsupported claims
and coverage gaps must lower the score.

Output JSON ONLY:
{{ "target_id": "FR-01", "artifact_type": "functional_requirement", "round": 1,
   "reasoning": "per-lens summary of what you checked",
   "critiques": [ {{ "lens": "grounding|coverage|contradiction", "severity": "low|medium|high",
                    "issue": "...", "evidence": "quote or 'missing'", "suggestion": "..." }} ],
   "score": 0.0, "passed": false }}
"""

JUDGE_PROMPT = """You are an impartial GROUNDEDNESS judge. You did not write this artifact.
Decide whether every factual claim in it is supported by the evidence passages below - the ONLY
admissible support. Be strict: an unsupported number, code, rule, or obligation is a failure.

Artifact:
{artifact_json}

Evidence passages:
{evidence}

Steps: (1) list the artifact's factual claims; (2) mark each supported or unsupported by the
evidence; (3) give the verdict.
Output JSON ONLY:
{{ "reasoning": "1-3 sentences on what you checked",
   "unsupported_claims": ["each unsupported claim, verbatim"],
   "groundedness": 0.0,
   "verdict": "grounded|partially_grounded|ungrounded" }}
"""

REFINE_PROMPT = """Artifact:
{artifact_json}

Red-team critiques to fix:
{critiques_json}

Grounding context (cite by [source]):
{context}

REASON BEFORE REWRITING: for each critique name the ROOT CAUSE (e.g. "claim had no source",
"missed the edge case for X"), then fix it WITHOUT introducing new ungrounded claims.
Output JSON ONLY:
{{ "reasoning": "root cause -> fix, per critique",
   "items": [ "<the corrected artifact(s), same schema as the original>" ] }}
"""
