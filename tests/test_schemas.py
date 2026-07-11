"""Real unit test: schema contracts hold. Run: pytest -q"""
from src.regtest_rag.schemas import TestCase, TestStep, CaseType, Citation, Track


def test_testcase_roundtrip():
    tc = TestCase(
        id="TC-001", scenario_id="SC-001", title="Reject unauthorised SEC code",
        track=Track.functional,
        case_type=CaseType.unhappy,
        preconditions=["Originator authorised for PPD, CCD only"],
        steps=[TestStep(step=1, action="Submit a WEB entry", expected="Entry rejected")],
        expected_result="File rejected with unauthorised-SEC reason",
        citations=[Citation(source="Project Horizon R-02", chunk_id="r02", quote="...")],
    )
    assert tc.case_type == "unhappy"
    assert tc.model_dump()["steps"][0]["step"] == 1
