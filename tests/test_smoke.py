"""Smoke test: config loads and Project Horizon requirements are present."""
from src.regtest_rag.config import load_settings, load_project_horizon


def test_settings_load():
    cfg = load_settings()
    assert "embedding" in cfg and "reranker" in cfg  # reranker is mandatory


def test_horizon_requirements():
    ph = load_project_horizon()
    ids = {r["id"] for r in ph["requirements"]}
    assert {"R-01", "R-02", "R-05", "R-06"}.issubset(ids)
