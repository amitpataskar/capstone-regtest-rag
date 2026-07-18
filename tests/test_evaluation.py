"""Evaluation logic tests — fake store and scripted judge, no models."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.regtest_rag import evaluation
from src.regtest_rag.schemas import SourceChunk

SPEC = ("Every originator must have a valid Company ID (10-char NACHA), company name, "
        "authorised SEC codes, and a linked settlement account before activation.")


class FakeStore:
    """Mimics VectorStore.get_chunks, including Chroma's rejection of duplicate ids."""
    def __init__(self, chunks):
        self.chunks = {c.chunk_id: c for c in chunks}

    def get_chunks(self, ids):
        if len(ids) != len(set(ids)):
            raise ValueError("Expected IDs to be unique")     # Chroma DuplicateIDError
        return [self.chunks[i] for i in ids if i in self.chunks]


STORE = FakeStore([SourceChunk(chunk_id="c1", source="engagement: originator_profile_spec",
                               track="techno-functional", doc_path="x", text=SPEC)])

GOOD = {"id": "TR-01", "statement": "Profiles must be validated.",
        "citations": [{"source": "engagement: originator_profile_spec", "chunk_id": "c1",
                       "quote": "Every originator must have a valid Company ID"}]}
BAD_ID = {"id": "TR-02", "statement": "x",
          "citations": [{"source": "s", "chunk_id": "ghost", "quote": "irrelevant"}]}
BAD_QUOTE = {"id": "TR-03", "statement": "x",
             "citations": [{"source": "s", "chunk_id": "c1", "quote": "this text is invented"}]}


class FakeLLM:
    def __init__(self, texts):
        self.texts = list(texts)

    def complete_text(self, system, prompt, max_tokens=None):
        return self.texts.pop(0)


def test_traceability_dedupes_repeated_chunk_citations():
    art = {"id": "TR-04", "statement": "x",
           "citations": [{"source": "s", "chunk_id": "c1", "quote": "Every originator"},
                         {"source": "s", "chunk_id": "c1", "quote": "authorised SEC codes"}]}
    t = evaluation.traceability(art, STORE)      # must not raise on the duplicate id
    assert t["traceable"] is True and t["n_chunk_found"] == 2


def test_traceability_good_citation():
    t = evaluation.traceability(GOOD, STORE)
    assert t["traceable"] is True
    assert t["n_chunk_found"] == 1 and t["n_quote_verbatim"] == 1


def test_traceability_missing_chunk_and_wrong_quote():
    assert evaluation.traceability(BAD_ID, STORE)["traceable"] is False
    assert evaluation.traceability(BAD_QUOTE, STORE)["traceable"] is False


def test_judge_parses_and_clamps():
    raw = json.dumps({"reasoning": "ok", "unsupported_claims": [],
                      "groundedness": 1.7, "verdict": "GROUNDED"})
    j = evaluation.judge_artifact(FakeLLM([raw]), GOOD, "evidence")
    assert j["groundedness"] == 1.0                     # clamped
    assert j["verdict"] == "grounded"                   # normalised


def test_judge_derives_verdict_from_score_when_malformed():
    raw = json.dumps({"groundedness": 0.3, "verdict": "meh"})
    j = evaluation.judge_artifact(FakeLLM([raw]), GOOD, "evidence")
    assert j["verdict"] == "ungrounded"


def test_judge_none_on_unparseable():
    assert evaluation.judge_artifact(FakeLLM(["nope", "still nope"]), GOOD, "e") is None


def test_summary_metrics():
    judged = {"a": {"groundedness": 1.0, "verdict": "grounded", "unsupported_claims": []},
              "b": {"groundedness": 0.4, "verdict": "ungrounded",
                    "unsupported_claims": ["x"]}}
    s = evaluation.summarize_judgements(judged)
    assert s["n_judged"] == 2
    assert s["mean_groundedness"] == 0.7
    assert s["pct_ungrounded"] == 50.0
    assert s["pct_with_unsupported_claim"] == 50.0
