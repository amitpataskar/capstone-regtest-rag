"""Red-team critic (single critic, multi-lens) + threshold-gated refinement loop.
The 'lift from red-teaming' is the project's headline metric.

Design notes:
- The critic returns a bespoke JSON shape (score/critiques/passed), not the writer
  envelope, so it is parsed here with one corrective retry (same reliability stance
  as generation.complete_envelope).
- target_id / artifact_type / round / passed are set by CODE, never trusted from the
  model: a 7B model happily echoes the prompt's example values.
- A refined artifact must re-resolve its citations against the grounding context or
  the refinement is rejected and the original kept — the enforced-grounding gate
  applies to rewrites exactly as it does to first drafts.
"""
from __future__ import annotations
import json
from typing import List, Optional, Tuple

from pydantic import ValidationError

from . import prompts
from .agents import context_block, _resolve_citations
from .generation import extract_json
from .schemas import (ArtifactType, Critique, CritiqueReport, RefinementRecord,
                      RetrievedChunk)

_CORRECTIVE = ("\n\nYOUR PREVIOUS OUTPUT WAS NOT VALID JSON. "
               "Return ONLY the JSON object described above - no prose, no fences.")


def _artifact_json(artifact) -> str:
    if hasattr(artifact, "model_dump_json"):
        return artifact.model_dump_json(indent=2)
    return json.dumps(artifact, indent=2)


def _build_report(parsed: dict, target_id: str, artifact_type: ArtifactType,
                  rnd: int, pass_threshold: float) -> CritiqueReport:
    """Turn the critic's parsed JSON into a validated CritiqueReport.
    Identity fields and the pass verdict are derived in code; the model contributes
    only its score and critique list. Score is clamped to [0, 1]."""
    critiques: List[Critique] = []
    for c in parsed.get("critiques") or []:
        if not isinstance(c, dict):
            continue
        try:
            critiques.append(Critique(
                lens=str(c.get("lens", "grounding")),
                severity=str(c.get("severity", "medium")),
                issue=str(c.get("issue", "")),
                suggestion=str(c.get("suggestion", "")),
            ))
        except ValidationError:
            continue
    try:
        score = float(parsed.get("score", 0.0))
    except (TypeError, ValueError):
        score = 0.0
    score = max(0.0, min(1.0, score))
    return CritiqueReport(target_id=target_id, artifact_type=artifact_type, round=rnd,
                          score=score, critiques=critiques,
                          passed=score >= pass_threshold)


def critique(llm, artifact, artifact_type: ArtifactType, ctx: List[RetrievedChunk],
             lenses: List[str], rnd: int,
             pass_threshold: float = 0.80) -> Optional[CritiqueReport]:
    """Score the artifact for grounding / coverage / contradiction; list issues + suggestions.
    Returns None if the critic's output is unparseable after one corrective retry —
    the caller records that visibly rather than inventing a score."""
    prompt = prompts.CRITIC_PROMPT.format(
        lenses=", ".join(lenses),
        artifact_json=_artifact_json(artifact),
        context=context_block(ctx))
    attempt = prompt
    for _ in range(2):
        raw = llm.complete_text(prompts.SYSTEM, attempt)
        parsed = extract_json(raw)
        if isinstance(parsed, dict) and "score" in parsed:
            target_id = getattr(artifact, "id", None) or (
                artifact.get("id", "?") if isinstance(artifact, dict) else "?")
            return _build_report(parsed, target_id, artifact_type, rnd, pass_threshold)
        attempt = prompt + _CORRECTIVE
    return None


def needs_refinement(report: CritiqueReport, pass_threshold: float) -> bool:
    """True while score < threshold (and round budget remains)."""
    return not report.passed and report.score < pass_threshold


def refine(llm, artifact, report: CritiqueReport, ctx: List[RetrievedChunk]):
    """Rewrite the artifact to resolve critiques while staying grounded.
    Returns the corrected artifact (same schema, same id), or None if the model's
    rewrite fails schema validation or loses citation grounding."""
    schema = type(artifact)
    critiques_json = json.dumps([c.model_dump() for c in report.critiques], indent=2)
    env = llm.complete_envelope(prompts.SYSTEM, prompts.REFINE_PROMPT.format(
        artifact_json=_artifact_json(artifact),
        critiques_json=critiques_json,
        context=context_block(ctx)), max_tokens=1600)
    base = artifact.model_dump(mode="json")
    for raw in env.get("items", []):
        if not isinstance(raw, dict):
            continue
        merged = {**base, **raw}
        merged["id"] = base["id"]                 # identity is stable across refinement
        if not _resolve_citations(merged, ctx):   # grounding gate applies to rewrites too
            continue
        try:
            return schema.model_validate(merged)
        except ValidationError:
            continue
    return None


def refine_loop(llm, artifact, artifact_type: ArtifactType, ctx: List[RetrievedChunk],
                lenses: List[str], max_rounds: int, pass_threshold: float
                ) -> Tuple[object, List[CritiqueReport], List[RefinementRecord]]:
    """Critique -> refine -> re-critique until pass_threshold or max_rounds.
    Returns (final_artifact, [CritiqueReport...], [RefinementRecord...]) for the lift metric.
    (The CLI runner drives critique()/refine() itself for per-call persistence; this
    wrapper is the in-process API and what the unit tests exercise.)"""
    reports: List[CritiqueReport] = []
    records: List[RefinementRecord] = []
    current = artifact
    first = critique(llm, current, artifact_type, ctx, lenses, rnd=1,
                     pass_threshold=pass_threshold)
    if first is None:
        return current, reports, records          # critic unparseable: visible as no reports
    reports.append(first)
    rounds = 0
    while needs_refinement(reports[-1], pass_threshold) and rounds < max_rounds:
        rounds += 1
        refined = refine(llm, current, reports[-1], ctx)
        changed = refined is not None
        if changed:
            current = refined
        after = critique(llm, current, artifact_type, ctx, lenses, rnd=rounds + 1,
                         pass_threshold=pass_threshold)
        if after is None:
            break
        records.append(RefinementRecord(
            target_id=reports[-1].target_id, artifact_type=artifact_type, round=rounds,
            before_score=reports[-1].score, after_score=after.score, changed=changed))
        reports.append(after)
        if not changed:
            break                                  # rewrite failed validation; stop burning calls
    return current, reports, records
