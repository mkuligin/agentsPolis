from __future__ import annotations

import os

import requests


class LLM:
    def __init__(self) -> None:
        # `LLM_PROVIDER` is the preferred env var, but `LLM_BACKEND` stays supported.
        self.backend = (os.getenv("LLM_PROVIDER") or os.getenv("LLM_BACKEND", "ollama")).lower()
        self.model = os.getenv("LLM_MODEL", "qwen3.5:2b")
        self.timeout = float(os.getenv("LLM_TIMEOUT", "60"))

    def generate(self, prompt: str) -> str:
        if self.backend == "ollama":
            return self._ollama(prompt)
        if self.backend == "openrouter":
            return self._openrouter(prompt)
        return self._mock(prompt)

    def _ollama(self, prompt: str) -> str:
        url = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434/api/generate")
        payload = {"model": self.model, "prompt": prompt, "stream": False}
        res = requests.post(url, json=payload, timeout=self.timeout)
        res.raise_for_status()
        return res.json().get("response", "").strip()

    def _openrouter(self, prompt: str) -> str:
        api_key = os.getenv("OPENROUTER_API_KEY", "")
        url = os.getenv("OPENROUTER_URL", "https://openrouter.ai/api/v1/chat/completions")
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
        }
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        res = requests.post(url, json=payload, headers=headers, timeout=self.timeout)
        res.raise_for_status()
        return res.json()["choices"][0]["message"]["content"].strip()

    def _mock(self, prompt: str) -> str:
        # Mock mode keeps the system runnable even when no real LLM is available.
        low = prompt.lower()
        if "json list" in low or '"type"' in low:
            return (
                '[{"type":"research","payload":{"topic":"collect constraints and references","goal":"implement minimal python solution"}},'
                '{"type":"code","payload":{"goal":"implement minimal python solution","context":"keep modules small"}}]'
            )
        if "review" in low:
            return "No critical issues found. Improve naming, add tests, and harden error handling."
        if "research" in low:
            return "Summary: keep modules small, use atomic file moves, and make task retries idempotent."
        return "Produce a minimal, robust Python implementation."
