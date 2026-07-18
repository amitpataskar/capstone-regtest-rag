"""Red-team critic/refine logic tests — scripted fake LLM, no model downloads."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.regtest_rag import red_team
from src.regtest_rag.schemas import (ArtifactType, Citation, RetrievedChunk, SourceChunk,
                                     TechnicalRequirement)

SPEC_TEXT = ("Every originator must have a valid Company ID (10-char NACHA), company name, "
             "authorised SEC codes, and a linked settlement account before activation.")

CTX = [RetrievedChunk(chunk=SourceChunk(
    chunk_id="c1", source="engagement: originator_profile_spec",
    track="techno-functional", doc_path="x", text=SPEC_TEXT), vector_score=0.9)]

ARTIFACT = TechnicalRequirement(
    id="TR-99", epic="E", title="Profile validation", statement="Validate profiles.",
    citations=[Citation(source="engagement: originator_profile_spec", chunk_id="c1",
                        quote="Every originator must have a valid Company ID")])


class FakeLLM:
    """Pops scripted responses; raises IndexError if the code makes unexpected calls."""
    def __init__(self, texts=None, envelopes=None):
        self.texts, self.envelopes = list(texts or []), list(envelopes or [])

    def complete_text(self, system, prompt, max_tokens=None):
        return self.texts.pop(0)

    def complete_envelope(self, system, prompt, max_tokens=None, retries=1):
        return self.envelopes.pop(0)


def critic_json(score, passed=True):
    # Deliberately wrong identity fields — the code must overwrite them.
    return json.dumps({"target_id": "FR-01", "artifact_type": "functional_requirement",
                       "round": 7, "reasoning": "checked",
                       "critiques": [{"lens": "grounding", "severity": "high",
                                      "issue": "unsupported claim", "evidence": "missing",
                                      "suggestion": "cite the spec"}],
                       "score": score, "passed": passed})


def refine_envelope():
    return {"reasoning": "fixed", "gaps": [], "items": [{
        "id": "WRONG-ID", "title": "Profile validation v2",
        "statement": "Validate all originator profile fields before activation.",
        "citations": [{"source": "engagement: originator_profile_spec", "chunk_id": "",
                       "quote": "Every originator must have a valid Company ID"}]}]}


def test_critique_uses_code_authoritative_fields():
    rep = red_team.critique(FakeLLM(texts=[critic_json(0.55, passed=True)]), ARTIFACT,
                            ArtifactType.technical_requirement, CTX,
                            ["grounding"], rnd=1, pass_threshold=0.80)
    assert rep.target_id == "TR-99"                       # not the model's echoed FR-01
    assert rep.artifact_type == ArtifactType.technical_requirement
    assert rep.round == 1
    assert rep.score == 0.55
    assert rep.passed is False                            # derived from threshold, not the model
    assert rep.critiques[0].lens == "grounding"


def test_critique_returns_none_on_unparseable_output():
    rep = red_team.critique(FakeLLM(texts=["no json here", "still no json"]), ARTIFACT,
                            ArtifactType.technical_requirement, CTX,
                            ["grounding"], rnd=1)
    assert rep is None


def test_refine_keeps_identity_and_resolves_citations():
    rep = red_team.critique(FakeLLM(texts=[critic_json(0.5)]), ARTIFACT,
                            ArtifactType.technical_requirement, CTX, ["grounding"], rnd=1)
    refined = red_team.refine(FakeLLM(envelopes=[refine_envelope()]), ARTIFACT, rep, CTX)
    assert isinstance(refined, TechnicalRequirement)
    assert refined.id == "TR-99"                          # identity survives the rewrite
    assert refined.statement.startswith("Validate all")
    assert refined.citations[0].chunk_id == "c1"          # re-resolved against context


def test_refine_rejects_ungrounded_rewrite():
    env = refine_envelope()
    env["items"][0]["citations"] = [{"source": "nowhere", "chunk_id": "", "quote": "invented"}]
    rep = red_team.critique(FakeLLM(texts=[critic_json(0.5)]), ARTIFACT,
                            ArtifactType.technical_requirement, CTX, ["grounding"], rnd=1)
    assert red_team.refine(FakeLLM(envelopes=[env]), ARTIFACT, rep, CTX) is None


def test_refine_loop_measures_lift():
    llm = FakeLLM(texts=[critic_json(0.5), critic_json(0.9)],
                  envelopes=[refine_envelope()])
    final, reports, records = red_team.refine_loop(
        llm, ARTIFACT, ArtifactType.technical_requirement, CTX,
        ["grounding"], max_rounds=2, pass_threshold=0.80)
    assert final.statement.startswith("Validate all")
    assert [r.score for r in reports] == [0.5, 0.9]
    assert len(records) == 1
    assert records[0].before_score == 0.5 and records[0].after_score == 0.9
    assert records[0].changed is True
    assert reports[-1].passed is True
