"""Systematic evaluation: Ragas/TruLens + LLM-as-judge + human-reviewed subset + traceability."""
from __future__ import annotations

from typing import List
from .schemas import GenerationResult, EvalRecord


def ragas_evaluate(results: List[GenerationResult]) -> List[EvalRecord]:
    """Faithfulness, answer relevancy, context precision/recall via Ragas."""
    raise NotImplementedError


def llm_judge(results: List[GenerationResult]) -> List[EvalRecord]:
    """LLM-as-judge groundedness verdicts (calibrate against the human subset)."""
    raise NotImplementedError


def traceability_accuracy(results: List[GenerationResult]) -> float:
    """% of generated test conditions whose citation maps to a correct source chunk."""
    raise NotImplementedError


def build_human_subset(results: List[GenerationResult], n: int) -> List[EvalRecord]:
    """Sample n artifacts for documented human review; export to data/outputs for labelling."""
    raise NotImplementedError
