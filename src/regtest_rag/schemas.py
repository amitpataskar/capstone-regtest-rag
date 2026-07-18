"""Pydantic data contracts shared across the multi-agent pipeline."""
from __future__ import annotations
from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field


class Track(str, Enum):
    regulatory = "regulatory"
    functional = "functional"
    technical = "technical"


class ArtifactType(str, Enum):
    functional_requirement = "functional_requirement"
    technical_requirement = "technical_requirement"
    scenario = "scenario"
    test_case = "test_case"
    test_data = "test_data"


class CaseType(str, Enum):
    happy = "happy"
    unhappy = "unhappy"
    edge = "edge"


class SourceChunk(BaseModel):
    chunk_id: str
    source: str                 # e.g. "eCFR 12 CFR 1005.11" or "engagement: nacha_format_mapping_spec"
    track: str                  # source layer: "regulatory" | "techno-functional"
    doc_path: str
    text: str
    metadata: dict = Field(default_factory=dict)


class RetrievedChunk(BaseModel):
    chunk: SourceChunk
    vector_score: float
    rerank_score: Optional[float] = None


class Citation(BaseModel):
    source: str
    chunk_id: str
    quote: str


class Epic(BaseModel):
    """A testable scope discovered from the engagement repository (pipeline entry point)."""
    id: str
    title: str
    scope_statement: str        # one line, usable directly as the generation scope
    description: str = ""
    citations: List[Citation] = Field(default_factory=list)


class FunctionalRequirement(BaseModel):
    id: str
    epic: str
    title: str
    statement: str
    track: Track = Track.functional
    acceptance_criteria: List[str] = Field(default_factory=list)
    citations: List[Citation] = Field(default_factory=list)


class TechnicalRequirement(BaseModel):
    id: str
    epic: str
    title: str
    statement: str
    track: Track = Track.technical
    interfaces_or_fields: List[str] = Field(default_factory=list)
    citations: List[Citation] = Field(default_factory=list)


class TestStep(BaseModel):
    step: int
    action: str
    expected: str


class TestCase(BaseModel):
    id: str
    scenario_id: str
    title: str
    track: Track
    case_type: CaseType
    preconditions: List[str] = Field(default_factory=list)
    steps: List[TestStep] = Field(default_factory=list)
    expected_result: str
    citations: List[Citation] = Field(default_factory=list)


class TestScenario(BaseModel):
    id: str
    requirement_id: str
    track: Track
    title: str
    description: str
    citations: List[Citation] = Field(default_factory=list)
    cases: List[TestCase] = Field(default_factory=list)


class TestData(BaseModel):
    case_id: str
    fmt: str = "nacha"          # synthetic, no PII
    records: List[str] = Field(default_factory=list)


# ---- red-team critique / refinement ----
class Critique(BaseModel):
    lens: str                   # grounding | coverage | contradiction
    severity: str               # low | medium | high
    issue: str
    suggestion: str


class CritiqueReport(BaseModel):
    target_id: str
    artifact_type: ArtifactType
    round: int
    score: float                # 0..1; >= pass_threshold means accept
    critiques: List[Critique] = Field(default_factory=list)
    passed: bool = False


class RefinementRecord(BaseModel):
    target_id: str
    artifact_type: ArtifactType
    round: int
    before_score: float
    after_score: float
    changed: bool


class EvalRecord(BaseModel):
    artifact_id: str
    artifact_type: ArtifactType
    track: Track
    faithfulness: Optional[float] = None
    answer_relevancy: Optional[float] = None
    context_precision: Optional[float] = None
    context_recall: Optional[float] = None
    traceability_ok: Optional[bool] = None
    judge_verdict: Optional[str] = None
    human_label: Optional[str] = None
