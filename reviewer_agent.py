from __future__ import annotations

from pathlib import Path

from agent_base import AgentBase


class ReviewerAgent(AgentBase):
    def __init__(self, root: str = "workspace") -> None:
        super().__init__("reviewer-agent", "review", root)

    def run_task(self, task: dict):
        project_dir = Path(self.root) / "project"
        snippets = []
        for path in sorted(project_dir.glob("*.py"))[:5]:
            # Limit review context so prompts stay bounded for smaller local models.
            snippets.append(f"# File: {path.name}\n{path.read_text(encoding='utf-8')[:1200]}")
        prompt = (
            "Review the following Python code and produce concise findings and improvements.\n"
            f"Task: {task['payload']}\n\n" + "\n\n".join(snippets or ["No code files found."])
        )
        review = self.llm.generate(prompt)
        out = Path(self.root) / "memory/session" / f"{task['id']}_review.txt"
        out.write_text(review + "\n", encoding="utf-8")
        return {"review_file": str(out)}
