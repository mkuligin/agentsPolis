from __future__ import annotations

import re
from pathlib import Path

from agent_base import AgentBase


class CoderAgent(AgentBase):
    def __init__(self, root: str = "workspace") -> None:
        super().__init__("coder-agent", "code", root)

    def run_task(self, task: dict):
        slug = re.sub(r"[^a-z0-9]+", "_", str(task["payload"]).lower()).strip("_") or task["id"]
        path = Path(self.root) / "project" / f"{slug[:50]}.py"
        if path.exists():
            # The prototype never overwrites generated files automatically.
            return {"skipped": str(path), "reason": "file already exists"}
        prompt = (
            "Write a minimal Python module for the task. Return code only.\n"
            f"Task: {task['payload']}"
        )
        body = self.llm.generate(prompt)
        if "```" in body:
            # Strip markdown fences because some models ignore the "code only" instruction.
            parts = body.split("```")
            body = parts[1].replace("python", "", 1).strip()
        if "def " not in body and "class " not in body:
            # Guardrail for weak model output so the task still produces a valid module.
            body = (
                '"""Generated stub."""\n\n'
                "def main():\n"
                f"    return {task['payload']!r}\n"
            )
        path.write_text(body.rstrip() + "\n", encoding="utf-8")
        return {"file": str(path)}
