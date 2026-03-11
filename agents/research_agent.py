from __future__ import annotations

from pathlib import Path

from agents.agent_base import AgentBase
from core.task_payloads import make_code_payload, research_topic
from core.task_queue import create_task, task_exists


class ResearchAgent(AgentBase):
    def __init__(self, root: str = "workspace") -> None:
        super().__init__("research-agent", "research", root)

    def run_task(self, task: dict):
        prompt = (
            "Research the topic, summarize implementation guidance in plain text, "
            "and note whether coding work is still required.\n"
            f"Topic: {research_topic(task['payload'])}"
        )
        summary = self.llm.generate(prompt)
        out = Path(self.root) / "memory/knowledge" / f"{task['id']}.txt"
        out.write_text(summary + "\n", encoding="utf-8")
        created = None
        code_payload = make_code_payload(task["payload"].get("goal", research_topic(task["payload"])), context=summary[:500])
        # This heuristic keeps the prototype simple: research can spawn more code work.
        if (
            "code" in summary.lower()
            and task.get("depth", 0) < 2
            and not task_exists(
                self.root,
                "code",
                parent_id=task["id"],
                payload=code_payload,
                statuses={"new", "retry", "running", "done"},
            )
        ):
            created = create_task(self.root, "code", code_payload, depth=task["depth"] + 1, parent_id=task["id"])
        return {"summary_file": str(out), "created_task": created["id"] if created else ""}
