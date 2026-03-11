from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from core.task_queue import iter_task_records


class IntegrationTests(unittest.TestCase):
    def test_full_pipeline_completes_with_mock_llm(self) -> None:
        root = Path(tempfile.mkdtemp())
        env = os.environ.copy()
        env["AGENT_WORKSPACE"] = str(root)
        env["LLM_PROVIDER"] = "mock"
        env["SYSTEM_GOAL"] = "implement a tiny service"

        proc = subprocess.Popen(
            [sys.executable, "run_system.py"],
            cwd=Path(__file__).parent.parent,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            deadline = time.time() + 20
            required = {"plan", "research", "code", "review"}
            while time.time() < deadline:
                done_types = {
                    task["type"]
                    for task in iter_task_records(root)
                    if task.get("status") == "done"
                }
                if required.issubset(done_types):
                    break
                time.sleep(0.5)
            else:
                stdout, stderr = proc.communicate(timeout=2)
                self.fail(
                    "pipeline did not finish required task types; "
                    f"done={sorted(done_types)} stdout={stdout!r} stderr={stderr!r}"
                )

            project_files = list((root / "project").glob("*.py"))
            review_files = list((root / "memory/session").glob("*_review.txt"))
            knowledge_files = list((root / "memory/knowledge").glob("*.txt"))

            self.assertTrue(project_files)
            self.assertTrue(review_files)
            self.assertTrue(knowledge_files)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)
            if proc.stdout:
                proc.stdout.close()
            if proc.stderr:
                proc.stderr.close()


if __name__ == "__main__":
    unittest.main()
