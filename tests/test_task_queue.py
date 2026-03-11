from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from core.task_payloads import make_code_payload
from core.task_queue import claim_task, create_task, ensure_workspace, load_task, restart_expired_tasks
from core.task_schema import TaskValidationError


class TaskQueueTests(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp())
        ensure_workspace(self.root)

    def _age_running_task(self, lock_path: Path, seconds: int = 5) -> None:
        task = json.loads(lock_path.read_text(encoding="utf-8"))
        task["created_at"] -= seconds
        task["started_at"] -= seconds
        lock_path.write_text(json.dumps(task), encoding="utf-8")

    def test_watchdog_requeues_expired_task_with_incremented_retries(self) -> None:
        create_task(self.root, "code", make_code_payload("x"), ttl=1, max_retries=2)
        lock_path = claim_task(self.root, "code", "agent")
        self.assertIsNotNone(lock_path)
        lock_path = Path(lock_path)

        self._age_running_task(lock_path)
        restarted = restart_expired_tasks(self.root)

        self.assertEqual(len(restarted), 1)
        task_path = self.root / "queue/tasks" / f"{restarted[0]}.json"
        task = load_task(task_path)
        self.assertEqual(task["status"], "retry")
        self.assertEqual(task["retries"], 1)
        self.assertEqual(task["error"], "ttl expired")
        self.assertIsNotNone(claim_task(self.root, "code", "agent-2"))

    def test_watchdog_marks_task_failed_when_retry_budget_is_exhausted(self) -> None:
        create_task(self.root, "code", make_code_payload("x"), ttl=1, retries=1, max_retries=1)
        lock_path = claim_task(self.root, "code", "agent")
        self.assertIsNotNone(lock_path)
        lock_path = Path(lock_path)

        self._age_running_task(lock_path)
        restarted = restart_expired_tasks(self.root)

        self.assertEqual(restarted, [])
        result_files = list((self.root / "queue/results").glob("*.json"))
        self.assertEqual(len(result_files), 1)
        task = load_task(result_files[0])
        self.assertEqual(task["status"], "failed")
        self.assertEqual(task["retries"], 2)
        self.assertEqual(task["error"], "retry limit exceeded")

    def test_load_task_rejects_invalid_schema(self) -> None:
        task_path = self.root / "queue/tasks" / "bad.json"
        task_path.write_text(json.dumps({"schema_version": 2, "id": "bad", "status": "new"}), encoding="utf-8")

        with self.assertRaises(TaskValidationError):
            load_task(task_path)

    def test_claim_task_skips_invalid_schema_files(self) -> None:
        invalid_path = self.root / "queue/tasks" / "broken.json"
        invalid_path.write_text(
            json.dumps(
                {
                    "id": "broken",
                    "type": "code",
                    "payload": make_code_payload("x"),
                    "status": "running",
                    "depth": 0,
                    "retries": 0,
                    "max_retries": 1,
                    "ttl": 60,
                    "parent_id": "",
                    "created_at": 1.0,
                    "updated_at": 1.0,
                    "schema_version": 2,
                }
            ),
            encoding="utf-8",
        )
        valid = create_task(self.root, "code", make_code_payload("ok"))

        claimed = claim_task(self.root, "code", "agent")

        self.assertIsNotNone(claimed)
        self.assertEqual(Path(claimed).stem, valid["id"])

    def test_load_task_migrates_legacy_string_payload_and_rewrites_file(self) -> None:
        task_path = self.root / "queue/tasks" / "legacy.json"
        task_path.write_text(
            json.dumps(
                {
                    "id": "legacy",
                    "type": "code",
                    "payload": "build feature",
                    "status": "new",
                    "depth": 0,
                    "retries": 0,
                    "max_retries": 3,
                    "ttl": 60,
                    "parent_id": "",
                    "created_at": 1.0,
                    "updated_at": 1.0,
                }
            ),
            encoding="utf-8",
        )

        task = load_task(task_path)

        self.assertEqual(task["schema_version"], 2)
        self.assertEqual(task["payload"]["goal"], "build feature")
        on_disk = json.loads(task_path.read_text(encoding="utf-8"))
        self.assertEqual(on_disk["schema_version"], 2)
        self.assertEqual(on_disk["payload"]["goal"], "build feature")


if __name__ == "__main__":
    unittest.main()
