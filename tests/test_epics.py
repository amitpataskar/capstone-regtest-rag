"""EPIC discovery tests — scripted fake LLM, no models."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.regtest_rag import agents
from src.regtest_rag.schemas import Epic, RetrievedChunk, SourceChunk

KB_TEXT = ("Originator profiles migrate from LedgerPro to PaymentCenter. Every originator "
           "must have a valid Company ID before activation.")

CTX = [RetrievedChunk(chunk=SourceChunk(
    chunk_id="k1", source="engagement: originator_profile_spec",
    track="techno-functional", doc_path="a.md", text=KB_TEXT), vector_score=1.0)]


class FakeLLM:
    def __init__(self, envelope):
        self.envelope = envelope

    def complete_envelope(self, system, prompt, max_tokens=None, retries=1):
        return self.envelope


def test_discover_epics_validates_and_renumbers():
    env = {"reasoning": "capabilities extracted", "gaps": [],
           "items": [{"id": "EPIC-9", "title": "Originator profile migration",
                      "scope_statement": "Originator profile migration and validation",
                      "description": "profiles move to PaymentCenter",
                      "citations": [{"source": "engagement: originator_profile_spec",
                                     "chunk_id": "", "quote": "Originator profiles migrate"}]}]}
    res = agents.discover_epics(FakeLLM(env), CTX)
    assert len(res.items) == 1 and res.dropped == 0
    epic = res.items[0]
    assert isinstance(epic, Epic)
    assert epic.id == "EPIC-01"                       # renumbered deterministically
    assert epic.citations[0].chunk_id == "k1"         # citation resolved to the KB chunk


def test_discover_epics_drops_uncited():
    env = {"reasoning": "", "gaps": [], "items": [
        {"id": "EPIC-1", "title": "Invented capability",
         "scope_statement": "Something the repository never mentions",
         "citations": [{"source": "nowhere", "chunk_id": "", "quote": "not in any doc"}]}]}
    res = agents.discover_epics(FakeLLM(env), CTX)
    assert res.items == [] and res.dropped == 1       # enforced-grounding gate holds
