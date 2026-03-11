from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from agents.coder_agent import CoderAgent
from agents.planner_agent import PlannerAgent
from agents.research_agent import ResearchAgent
from agents.reviewer_agent import ReviewerAgent
from core.task_payloads import make_code_payload, make_plan_payload, make_research_payload, make_review_payload
from core.task_queue import ensure_workspace, iter_task_records


class StubLLM:
    def __init__(self, response: str) -> None:
        self.response = response

    def generate(self, prompt: str) -> str:
        return self.response


class AgentFlowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp())
        ensure_workspace(self.root)

    def test_planner_filters_out_review_tasks(self) -> None:
        agent = PlannerAgent(str(self.root))
        agent.llm = StubLLM(
            '[{"type":"research","payload":{"topic":"r","goal":"build feature"}},{"type":"review","payload":{"goal":"rv","files":[]}},{"type":"code","payload":{"goal":"c"}}]'
        )

        result = agent.run_task({"id": "plan-1", "payload": make_plan_payload("build feature"), "max_retries": 3, "ttl": 60, "depth": 0})

        created = list(iter_task_records(self.root, include_results=False))
        self.assertEqual(len(created), 2)
        self.assertEqual({task["type"] for task in created}, {"research", "code"})
        self.assertEqual(len(result["subtasks"]), 2)

    def test_coder_creates_single_review_follow_up(self) -> None:
        agent = CoderAgent(str(self.root))
        agent.llm = StubLLM("def main():\n    return 'ok'\n")
        task = {"id": "code-1", "payload": make_code_payload("build feature"), "depth": 0}

        first = agent.run_task(task)
        second = agent.run_task(task)

        reviews = [task for task in iter_task_records(self.root) if task["type"] == "review"]
        self.assertEqual(len(reviews), 1)
        self.assertTrue(first["review_task"])
        self.assertEqual(second["review_task"], "")

    def test_reviewer_retries_when_no_code_exists(self) -> None:
        agent = ReviewerAgent(str(self.root))
        agent.llm = StubLLM("unused")

        with self.assertRaisesRegex(RuntimeError, "no generated code available for review"):
            agent.run_task({"id": "review-1", "payload": make_review_payload("build feature")})

    def test_research_creates_single_code_follow_up(self) -> None:
        agent = ResearchAgent(str(self.root))
        agent.llm = StubLLM("Summary: code is still required.")
        task = {"id": "research-1", "payload": make_research_payload("build feature", goal="build feature"), "depth": 0}

        first = agent.run_task(task)
        second = agent.run_task(task)

        codes = [task for task in iter_task_records(self.root) if task["type"] == "code"]
        self.assertEqual(len(codes), 1)
        self.assertTrue(first["created_task"])
        self.assertEqual(second["created_task"], "")


if __name__ == "__main__":
    unittest.main()
