"""
Writer agents = one local LLM with distinct role prompts (a pipeline, not five systems).

Each agent: assemble grounded context -> reasoning-aware prompt (v0.3.0) -> parse the
{reasoning, items, gaps} envelope -> validate every item against its Pydantic schema ->
enforce citations -> resolve each citation back to a retrieved chunk (traceability).

Invalid or uncited items are DROPPED and counted, never silently repaired — the drop
counts surface in the run report and the transparency log.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import List
from pydantic import ValidationError

from . import prompts
from .schemas import (Epic, FunctionalRequirement, TechnicalRequirement, TestScenario,
                      TestCase, RetrievedChunk, Track)

MAX_CHUNK_CHARS = 1200      # per-chunk cap when assembling context (fits n_ctx comfortably)


@dataclass
class AgentResult:
    """Validated items plus the reasoning/gaps captured for the transparency log."""
    items: list = field(default_factory=list)
    reasoning: str = ""
    gaps: list = field(default_factory=list)
    dropped: int = 0                     # items that failed schema/citation validation
    parse_failure: bool = False


def context_block(retrieved: List[RetrievedChunk]) -> str:
    """Format retrieved chunks as '[source] text' blocks — the ONLY material agents may use."""
    parts = []
    for r in retrieved:
        text = r.chunk.text[:MAX_CHUNK_CHARS]
        parts.append(f"[{r.chunk.source}] {text}")
    return "\n\n".join(parts)


def _resolve_citations(item: dict, retrieved: List[RetrievedChunk]) -> bool:
    """Fill chunk_id on each citation by matching its quote/source to a retrieved chunk.
    Returns False if the item has no resolvable citation at all (=> drop it)."""
    citations = item.get("citations") or []
    resolved_any = False
    for cit in citations:
        quote = (cit.get("quote") or "").strip()
        src = (cit.get("source") or "").strip().strip("[]")
        for r in retrieved:
            quote_hit = bool(quote) and (quote[:80].lower() in r.chunk.text.lower())
            source_hit = bool(src) and (src.lower() in r.chunk.source.lower()
                                        or r.chunk.source.lower() in src.lower())
            if quote_hit or source_hit:
                cit["chunk_id"] = r.chunk.chunk_id
                cit["source"] = r.chunk.source          # normalise to canonical label
                resolved_any = True
                break
    return resolved_any


def _validate(envelope: dict, schema, retrieved: List[RetrievedChunk],
              renumber_prefix: str, **defaults) -> AgentResult:
    """Validate envelope items against `schema`; enforce >=1 resolvable citation; renumber IDs."""
    result = AgentResult(reasoning=envelope.get("reasoning", ""),
                         gaps=envelope.get("gaps", []) or [],
                         parse_failure=bool(envelope.get("_parse_failure")))
    idx = 0
    for raw in envelope.get("items", []):
        if not isinstance(raw, dict):
            result.dropped += 1
            continue
        raw = {**defaults, **raw}                        # fill required fields the model omitted
        if not _resolve_citations(raw, retrieved):       # enforced grounding: no citation -> drop
            result.dropped += 1
            continue
        idx += 1
        raw["id"] = f"{renumber_prefix}-{idx:02d}"       # deterministic, collision-free IDs
        try:
            result.items.append(schema.model_validate(raw))
        except ValidationError:
            result.dropped += 1
            idx -= 1
    return result


# ------------------------------------------------------------------ the writer roles
def discover_epics(llm, retrieved: List[RetrievedChunk]) -> AgentResult:
    """Scope discovery: derive testable EPICs from the engagement repository itself,
    so the pipeline's entry point is the repository, not a human-typed scope.
    Same enforced-grounding gate as every writer: an uncited EPIC is dropped."""
    env = llm.complete_envelope(prompts.SYSTEM, prompts.EPIC_DISCOVERY_PROMPT.format(
        context=context_block(retrieved)))
    return _validate(env, Epic, retrieved, "EPIC")


def write_functional_requirements(llm, scope: str, retrieved: List[RetrievedChunk]) -> AgentResult:
    env = llm.complete_envelope(prompts.SYSTEM, prompts.FUNCTIONAL_REQ_PROMPT.format(
        scope=scope, context=context_block(retrieved)))
    return _validate(env, FunctionalRequirement, retrieved, "FR",
                     epic=scope, track=Track.functional)


def write_technical_requirements(llm, scope: str, retrieved: List[RetrievedChunk]) -> AgentResult:
    env = llm.complete_envelope(prompts.SYSTEM, prompts.TECHNICAL_REQ_PROMPT.format(
        scope=scope, context=context_block(retrieved)))
    return _validate(env, TechnicalRequirement, retrieved, "TR",
                     epic=scope, track=Track.technical)


def write_scenarios(llm, requirement, retrieved: List[RetrievedChunk]) -> AgentResult:
    env = llm.complete_envelope(prompts.SYSTEM, prompts.SCENARIO_PROMPT.format(
        req_id=requirement.id, track=requirement.track.value,
        req_text=requirement.statement, context=context_block(retrieved)))
    return _validate(env, TestScenario, retrieved, f"SC-{requirement.id}",
                     requirement_id=requirement.id, track=requirement.track)


def write_cases(llm, scenario: TestScenario, retrieved: List[RetrievedChunk]) -> AgentResult:
    env = llm.complete_envelope(prompts.SYSTEM, prompts.CASE_PROMPT.format(
        scenario_title=scenario.title, track=scenario.track.value,
        scenario_description=scenario.description, context=context_block(retrieved)))
    return _validate(env, TestCase, retrieved, f"TC-{scenario.id}",
                     scenario_id=scenario.id, track=scenario.track)
