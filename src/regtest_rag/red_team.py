"""Red-team critic (single critic, multi-lens) + threshold-gated refinement loop.
The 'lift from red-teaming' is the project's headline metric."""
from __future__ import annotations
from typing import List
from .schemas import CritiqueReport, RetrievedChunk, RefinementRecord


def critique(llm, artifact, artifact_type, ctx: List[RetrievedChunk], lenses: List[str], rnd: int) -> CritiqueReport:
    """Score the artifact for grounding / coverage / contradiction; list issues + suggestions."""
    raise NotImplementedError


def needs_refinement(report: CritiqueReport, pass_threshold: float) -> bool:
    """True while score < threshold (and round budget remains)."""
    return not report.passed and report.score < pass_threshold


def refine(llm, artifact, report: CritiqueReport, ctx: List[RetrievedChunk]):
    """Rewrite the artifact to resolve critiques while staying grounded. Returns new artifact."""
    raise NotImplementedError


def refine_loop(llm, artifact, artifact_type, ctx, lenses, max_rounds, pass_threshold):
    """Generate->critique->refine until pass_threshold or max_rounds.
    Returns (final_artifact, [CritiqueReport...], [RefinementRecord...]) for the lift metric."""
    raise NotImplementedError
