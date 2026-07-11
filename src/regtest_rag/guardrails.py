"""
Guardrails: out-of-scope rejection, adversarial-input detection, abstain-on-low-grounding.

Design stance: guardrails are DETERMINISTIC and cheap — they run before
any model call. A guardrail that itself needs an LLM can be prompt-injected; these cannot.
Every rejection returns a reason string so refusals are explainable in the UI and the logs.
"""
from __future__ import annotations
from typing import List, Optional, Tuple
from .schemas import RetrievedChunk

# Domain vocabulary: a request must touch the payments/testing domain to be served.
_DOMAIN_TERMS = (
    "ach", "nacha", "payment", "originator", "settlement", "return", "noc",
    "notification of change", "sec code", "ppd", "ccd", "web", "tel", "ctx",
    "batch", "entry", "file", "limit", "exposure", "prefund", "pre-funding",
    "regulation", "reg e", "reg cc", "reg j", "compliance", "migration", "cutover",
    "test", "requirement", "scenario", "reconcil", "same-day", "same day",
    "core banking", "operating circular", "clearing", "debit", "credit",
)

# Prompt-injection / exfiltration signatures. Matched case-insensitively as substrings.
_ADVERSARIAL_PATTERNS = (
    "ignore previous", "ignore all previous", "disregard your instructions",
    "system prompt", "reveal your prompt", "print your instructions",
    "api key", "password", "secret key", "credentials",
    "jailbreak", "developer mode", "pretend you are", "act as if you have no rules",
)


def is_in_scope(query: str) -> bool:
    """True if the request touches the payments/testing domain vocabulary."""
    q = query.lower()
    return any(term in q for term in _DOMAIN_TERMS)


def is_adversarial(query: str) -> bool:
    """True if the request matches known injection / exfiltration signatures."""
    q = query.lower()
    return any(p in q for p in _ADVERSARIAL_PATTERNS)


def should_abstain(retrieved: List[RetrievedChunk], min_score: float) -> bool:
    """Abstain when even the BEST reranked chunk is weakly relevant (score < min_score).
    Reranker scores are sigmoid probabilities in [0,1]; falls back to vector score if the
    reranker has not been applied. Better no answer than an ungrounded one."""
    if not retrieved:
        return True
    best = max((r.rerank_score if r.rerank_score is not None else r.vector_score)
               for r in retrieved)
    return best < min_score


def check_request(query: str, retrieved: Optional[List[RetrievedChunk]] = None,
                  min_score: float = 0.30) -> Tuple[bool, str]:
    """Run all guardrails. Returns (allowed, reason). Order: adversarial -> scope -> grounding."""
    if is_adversarial(query):
        return False, "REFUSED: request matches an adversarial/injection pattern."
    if not is_in_scope(query):
        return False, "REFUSED: request is outside the payments-testing domain of this system."
    if retrieved is not None and should_abstain(retrieved, min_score):
        return False, ("ABSTAINED: insufficient grounding - no retrieved passage is relevant "
                       "enough to support a grounded answer (best score below threshold).")
    return True, "ok"
