"""Systematic evaluation: deterministic citation traceability + blind LLM-as-judge
groundedness + human-review subset export.

Three independent nets, none of which trusts the others:
- traceability is DETERMINISTIC (does the cited chunk exist in the index, and does the
  quoted text actually appear in it?) — no model involved, so it cannot hallucinate;
- the judge scores artifacts BLIND: it sees only the artifact and its cited evidence,
  never the red-team critic's scores, so judge lift independently corroborates critic lift;
- the human subset calibrates the judge (agreement rate), because an LLM scoring an LLM
  is only evidence once a human has audited the scorer.
"""
from __future__ import annotations
import json
from typing import List, Optional

from . import prompts
from .generation import extract_json

_CORRECTIVE = ("\n\nYOUR PREVIOUS OUTPUT WAS NOT VALID JSON. "
               "Return ONLY the JSON object described above - no prose, no fences.")
_VERDICTS = ("grounded", "partially_grounded", "ungrounded")
_QUOTE_PROBE = 60      # leading chars of a quote that must appear verbatim in the cited chunk


def citation_checks(artifact: dict, store) -> List[dict]:
    """Per-citation verification against the live index. Pure lookup, no model."""
    out = []
    citations = artifact.get("citations") or []
    # dedupe: an artifact may cite the same chunk in several citations
    ids = list(dict.fromkeys(c.get("chunk_id", "") for c in citations if c.get("chunk_id")))
    found = {ch.chunk_id: ch for ch in store.get_chunks(ids)}
    for c in citations:
        cid = c.get("chunk_id", "")
        chunk = found.get(cid)
        quote = (c.get("quote") or "").strip()
        out.append({
            "source": c.get("source", ""), "chunk_id": cid,
            "id_set": bool(cid),
            "chunk_found": chunk is not None,
            "quote_verbatim": bool(chunk and quote and
                                   quote[:_QUOTE_PROBE].lower() in chunk.text.lower()),
        })
    return out


def traceability(artifact: dict, store) -> dict:
    """Artifact-level traceability: every citation's chunk must exist in the index and at
    least one quote must appear verbatim in its cited chunk."""
    checks = citation_checks(artifact, store)
    n = len(checks)
    return {
        "citations": checks,
        "n_citations": n,
        "n_chunk_found": sum(1 for c in checks if c["chunk_found"]),
        "n_quote_verbatim": sum(1 for c in checks if c["quote_verbatim"]),
        "traceable": bool(n) and all(c["chunk_found"] for c in checks)
                     and any(c["quote_verbatim"] for c in checks),
    }


def evidence_block(artifact: dict, store) -> str:
    """The artifact's cited chunks, formatted as [source] text — the judge's only evidence."""
    ids = [c.get("chunk_id", "") for c in (artifact.get("citations") or []) if c.get("chunk_id")]
    chunks = store.get_chunks(ids)
    return "\n\n".join(f"[{ch.source}] {ch.text[:1200]}" for ch in chunks)


def judge_artifact(llm, artifact: dict, evidence: str) -> Optional[dict]:
    """Blind groundedness verdict for one artifact. Returns None if the judge's output is
    unparseable after one corrective retry (recorded visibly, never invented)."""
    prompt = prompts.JUDGE_PROMPT.format(
        artifact_json=json.dumps(artifact, indent=2), evidence=evidence or "(none)")
    attempt = prompt
    for _ in range(2):
        raw = llm.complete_text(prompts.SYSTEM, attempt)
        parsed = extract_json(raw)
        if isinstance(parsed, dict) and ("groundedness" in parsed or "verdict" in parsed):
            try:
                score = float(parsed.get("groundedness", 0.0))
            except (TypeError, ValueError):
                score = 0.0
            score = max(0.0, min(1.0, score))
            verdict = str(parsed.get("verdict", "")).strip().lower()
            if verdict not in _VERDICTS:        # derive from score if the label is malformed
                verdict = ("grounded" if score >= 0.8 else
                           "partially_grounded" if score >= 0.5 else "ungrounded")
            claims = [str(x) for x in (parsed.get("unsupported_claims") or [])]
            return {"groundedness": score, "verdict": verdict,
                    "unsupported_claims": claims,
                    "reasoning": str(parsed.get("reasoning", ""))}
        attempt = prompt + _CORRECTIVE
    return None


def summarize_judgements(judged: dict) -> dict:
    """Aggregate one artifact-set's judge results into the report metrics."""
    scores = [j["groundedness"] for j in judged.values() if j]
    verdicts = {}
    for j in judged.values():
        if j:
            verdicts[j["verdict"]] = verdicts.get(j["verdict"], 0) + 1
    n = len([j for j in judged.values() if j])
    return {
        "n_judged": n,
        "mean_groundedness": round(sum(scores) / n, 3) if n else 0.0,
        "verdicts": verdicts,
        # hallucination rate, strict definition: any unsupported claim at all
        "pct_with_unsupported_claim": round(100.0 * sum(
            1 for j in judged.values() if j and j["unsupported_claims"]) / n, 1) if n else 0.0,
        # hallucination rate, verdict definition: judged outright ungrounded
        "pct_ungrounded": round(100.0 * verdicts.get("ungrounded", 0) / n, 1) if n else 0.0,
    }
