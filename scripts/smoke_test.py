from __future__ import annotations

import os
import time

from core.llm_adapter import LLM


def main() -> None:
    os.environ.setdefault("LLM_TIMEOUT", "300")
    prompt = os.getenv("SMOKE_PROMPT", "ok")
    llm = LLM()
    started = time.time()
    print(f"provider={llm.backend}")
    print(f"model={llm.model}")
    print(f"timeout={llm.timeout}")
    print(f"prompt={prompt!r}")
    print("waiting for response...")
    text = llm.generate(prompt)
    elapsed = time.time() - started
    print(f"elapsed={elapsed:.1f}s")
    print("response:")
    print(text.strip())


if __name__ == "__main__":
    main()
