"""
Local LLM wrapper with schema-validated JSON output.

Runs Qwen 2.5 7B Instruct (GGUF, 4-bit quantised) locally via llama-cpp-python — zero cash
cost, nothing leaves the machine. Every call returns the reasoning-aware envelope
{reasoning, items, gaps}; `items` are validated by the caller against Pydantic schemas.

Reliability pattern: the local model is NOT grammar-constrained, so we
prompt for strict JSON, then parse defensively, then RETRY once with an explicit
"your output was invalid" corrective message. Invalid items are dropped, not repaired
silently — a dropped item is visible in the logs; a silently mangled one is not.
"""
from __future__ import annotations
import json
import re
from typing import Any, Optional


def extract_json(text: str) -> Optional[Any]:
    """Pull the first JSON value out of model output that may contain prose or fences."""
    text = text.strip()
    # 1) whole output is JSON
    try:
        return json.loads(text)
    except (json.JSONDecodeError, ValueError):
        pass
    # 2) fenced ```json ... ``` block
    m = re.search(r"```(?:json)?\s*(.+?)```", text, re.S)
    if m:
        try:
            return json.loads(m.group(1).strip())
        except (json.JSONDecodeError, ValueError):
            pass
    # 3) first '{' or '[' to the matching end — try progressively shorter suffixes
    for opener, closer in (("{", "}"), ("[", "]")):
        start = text.find(opener)
        if start < 0:
            continue
        end = text.rfind(closer)
        while end > start:
            try:
                return json.loads(text[start:end + 1])
            except (json.JSONDecodeError, ValueError):
                end = text.rfind(closer, start, end)
    return None


class LLM:
    """Local Qwen 2.5 7B via llama-cpp-python. Loaded lazily (first call), kept resident."""

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self._model = None

    def _load(self):
        if self._model is None:
            from llama_cpp import Llama
            try:
                self._model = Llama(
                    model_path=self.cfg["model_path"],
                    n_ctx=int(self.cfg.get("n_ctx", 8192)),
                    verbose=False,
                )
            except ValueError as exc:
                raise RuntimeError(
                    f"Could not load the LLM from {self.cfg['model_path']}. If the file "
                    "exists, this is usually memory pressure — most often ANOTHER pipeline "
                    "run is already holding the model on this machine. Wait for it to "
                    "finish, then re-run this stage; every stage resumes from persisted "
                    "state, so nothing is lost.") from exc
        return self._model

    def complete_text(self, system: str, prompt: str, max_tokens: int | None = None) -> str:
        model = self._load()
        out = model.create_chat_completion(
            messages=[{"role": "system", "content": system},
                      {"role": "user", "content": prompt}],
            temperature=float(self.cfg.get("temperature", 0.2)),
            max_tokens=max_tokens or int(self.cfg.get("max_tokens", 1200)),
        )
        return out["choices"][0]["message"]["content"] or ""

    def complete_envelope(self, system: str, prompt: str, max_tokens: int | None = None,
                          retries: int = 1) -> dict:
        """Return the parsed {reasoning, items, gaps} envelope (dict). On unparseable output,
        retry once with a corrective instruction; on final failure return an empty envelope
        with the raw text preserved for the transparency log."""
        attempt_prompt = prompt
        raw = ""
        for attempt in range(retries + 1):
            raw = self.complete_text(system, attempt_prompt, max_tokens=max_tokens)
            parsed = extract_json(raw)
            if isinstance(parsed, dict) and "items" in parsed:
                parsed.setdefault("reasoning", "")
                parsed.setdefault("gaps", [])
                return parsed
            if isinstance(parsed, list):                      # model returned bare items list
                return {"reasoning": "", "items": parsed, "gaps": []}
            attempt_prompt = (prompt + "\n\nYOUR PREVIOUS OUTPUT WAS NOT VALID JSON. "
                              "Return ONLY the JSON object described above - no prose, no fences.")
        return {"reasoning": "", "items": [], "gaps": [],
                "_parse_failure": True, "_raw": raw[:2000]}
