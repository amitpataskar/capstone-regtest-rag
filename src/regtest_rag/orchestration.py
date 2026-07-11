"""LangGraph wiring of the domain-agnostic multi-agent pipeline.

Flow:
  load knowledge sources -> index
  -> guardrails (in-scope? adversarial?)
  -> retrieve + rerank
  -> Agent: functional requirements   -> red-team refine loop
  -> Agent: technical requirements    -> red-team refine loop
  -> Agent: scenarios                 -> red-team refine loop
  -> Agent: test cases                -> red-team refine loop
  -> Agent: test data                 -> red-team refine loop
  -> (stretch) execution against deterministic simulator
  -> evaluation (Ragas/TruLens + judge + human subset + critique-lift)
"""
from __future__ import annotations


def build_pipeline(cfg: dict):
    """Construct and compile the LangGraph. Nodes = agents + critic; edges include refine loops."""
    raise NotImplementedError


def run_pipeline(scope: str, cfg: dict) -> dict:
    """Run the full pipeline for a scope/EPIC. Returns artifacts + critique/refine history + eval."""
    raise NotImplementedError
