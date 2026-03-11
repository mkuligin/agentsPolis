from __future__ import annotations

import re
from pathlib import Path

from agents.agent_base import AgentBase
from core.task_payloads import code_goal, code_target_file, make_review_payload
from core.task_queue import create_task, task_exists


class CoderAgent(AgentBase):
    def __init__(self, root: str = "workspace") -> None:
        super().__init__("coder-agent", "code", root)

    def run_task(self, task: dict):
        goal = code_goal(task["payload"])
        target_file = code_target_file(task["payload"])
        if target_file:
            path = Path(target_file)
            if not path.is_absolute():
                path = Path(self.root) / Path(target_file).name
        else:
            slug = re.sub(r"[^a-z0-9]+", "_", goal.lower()).strip("_") or task["id"]
            path = Path(self.root) / "project" / f"{slug[:50]}.py"
        created_review = ""
        if path.exists():
            # The prototype never overwrites generated files automatically.
            created_review = self._ensure_review_task(task, path)
            return {"skipped": str(path), "reason": "file already exists", "review_task": created_review}
        prompt = (
            "Write a minimal Python module for the task. Return code only.\n"
            f"Task: {goal}"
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
                f"    return {goal!r}\n"
            )
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body.rstrip() + "\n", encoding="utf-8")
        created_review = self._ensure_review_task(task, path)
        return {"file": str(path), "review_task": created_review}

    def _ensure_review_task(self, task: dict, path: Path) -> str:
        review_payload = make_review_payload(code_goal(task["payload"]), files=[str(path)])
        if task_exists(
            self.root,
            "review",
            parent_id=task["id"],
            payload=review_payload,
            statuses={"new", "retry", "running", "done"},
        ):
            return ""
        created = create_task(self.root, "review", review_payload, depth=task.get("depth", 0) + 1, parent_id=task["id"])
        return created["id"]
