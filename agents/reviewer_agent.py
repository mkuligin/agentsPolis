from __future__ import annotations

from pathlib import Path

from agents.agent_base import AgentBase
from core.task_payloads import review_files, review_goal


class ReviewerAgent(AgentBase):
    def __init__(self, root: str = "workspace") -> None:
        super().__init__("reviewer-agent", "review", root)

    def run_task(self, task: dict):
        requested_files = [Path(path) for path in review_files(task["payload"])]
        code_files = [path for path in requested_files if path.exists()]
        if not code_files:
            project_dir = Path(self.root) / "project"
            code_files = sorted(project_dir.glob("*.py"))[:5]
        if not code_files:
            raise RuntimeError("no generated code available for review")
        snippets = []
        for path in code_files:
            # Limit review context so prompts stay bounded for smaller local models.
            snippets.append(f"# File: {path.name}\n{path.read_text(encoding='utf-8')[:1200]}")
        prompt = (
            "Review the following Python code and produce concise findings and improvements.\n"
            f"Task: {review_goal(task['payload'])}\n\n" + "\n\n".join(snippets)
        )
        review = self.llm.generate(prompt)
        out = Path(self.root) / "memory/session" / f"{task['id']}_review.txt"
        out.write_text(review + "\n", encoding="utf-8")
        return {"review_file": str(out)}
