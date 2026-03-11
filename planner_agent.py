from __future__ import annotations

import json

from agent_base import AgentBase
from task_queue import spawn_subtasks


class PlannerAgent(AgentBase):
    def __init__(self, root: str = "workspace") -> None:
        super().__init__("planner-agent", "plan", root)

    def run_task(self, task: dict):
        # The planner is responsible only for decomposition, not execution.
        prompt = (
            "Break the request into a JSON list of tasks. "
            'Each item must have "type" and "payload". '
            'Use only research, code, review.\n'
            f"Request: {task['payload']}"
        )
        raw = self.llm.generate(prompt)
        try:
            items = json.loads(raw)
        except json.JSONDecodeError:
            # Fall back to a deterministic default plan if the model emits invalid JSON.
            items = [
                {"type": "research", "payload": task["payload"]},
                {"type": "code", "payload": task["payload"]},
                {"type": "review", "payload": task["payload"]},
            ]
        created = spawn_subtasks(self.root, task, items)
        return {"subtasks": [item["id"] for item in created], "raw_plan": raw}
