from __future__ import annotations

import json

from agents.agent_base import AgentBase
from core.task_payloads import make_code_payload, make_research_payload, normalize_subtask_payload, plan_goal
from core.task_queue import spawn_subtasks


class PlannerAgent(AgentBase):
    def __init__(self, root: str = "workspace") -> None:
        super().__init__("planner-agent", "plan", root)

    def run_task(self, task: dict):
        # The planner is responsible only for decomposition, not execution.
        prompt = (
            "Break the request into a JSON list of tasks. "
            'Each item must have "type" and "payload". '
            'Use only research and code. Review is scheduled after successful code generation.\n'
            f"Request: {plan_goal(task['payload'])}"
        )
        raw = self.llm.generate(prompt)
        try:
            items = json.loads(raw)
        except json.JSONDecodeError:
            # Fall back to a deterministic default plan if the model emits invalid JSON.
            items = [
                {"type": "research", "payload": make_research_payload(plan_goal(task["payload"]), goal=plan_goal(task["payload"]))},
                {"type": "code", "payload": make_code_payload(plan_goal(task["payload"]))},
            ]
        filtered_items = []
        for item in items:
            task_type = item.get("type")
            if task_type not in {"research", "code"}:
                continue
            filtered_items.append(
                {
                    "type": task_type,
                    "payload": normalize_subtask_payload(task_type, item.get("payload", {}), task["payload"]),
                }
            )
        if not filtered_items:
            filtered_items = [{"type": "code", "payload": make_code_payload(plan_goal(task["payload"]))}]
        created = spawn_subtasks(self.root, task, filtered_items)
        return {"subtasks": [item["id"] for item in created], "raw_plan": raw}
