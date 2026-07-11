"""Configuration loader. Single source of truth for paths, models, and parameters."""
from __future__ import annotations
import os
from pathlib import Path
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]


def _load_yaml(rel: str) -> dict:
    with open(REPO_ROOT / rel, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_settings() -> dict:
    """Return settings.yaml as a dict with paths resolved to absolute.

    REGTEST_LLM_MODEL_PATH, if set, overrides llm.model_path so evaluators can
    point at their local GGUF file without editing settings.yaml.
    """
    cfg = _load_yaml("config/settings.yaml")
    for key, rel in cfg.get("paths", {}).items():
        cfg["paths"][key] = str((REPO_ROOT / rel).resolve())
    env_model = os.environ.get("REGTEST_LLM_MODEL_PATH")
    if env_model and "llm" in cfg:
        cfg["llm"]["model_path"] = env_model
    return cfg


def load_project_horizon() -> dict:
    """Return the fictional system-under-test config (requirements to test)."""
    return _load_yaml("config/project_horizon.yaml")
