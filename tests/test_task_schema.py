from __future__ import annotations

import unittest

from core.task_payloads import make_code_payload, make_plan_payload
from core.task_schema import TaskValidationError, validate_task


def make_task(**overrides):
    task = {
        "schema_version": 2,
        "id": "task-1",
        "type": "code",
        "payload": make_code_payload("build feature"),
        "status": "done",
        "depth": 0,
        "retries": 0,
        "max_retries": 3,
        "ttl": 60,
        "parent_id": "",
        "created_at": 1.0,
        "updated_at": 1.0,
        "result": {"file": "workspace/project/build_feature.py", "review_task": "task-2"},
    }
    task.update(overrides)
    return task


class TaskSchemaTests(unittest.TestCase):
    def test_done_task_requires_typed_result(self) -> None:
        with self.assertRaisesRegex(TaskValidationError, "code result must include file or skipped"):
            validate_task(make_task(result={"unexpected": True}))

    def test_failed_task_requires_error(self) -> None:
        with self.assertRaisesRegex(TaskValidationError, "failed task must include error"):
            validate_task(make_task(status="failed", result=None))

    def test_running_task_requires_started_at(self) -> None:
        with self.assertRaisesRegex(TaskValidationError, "running task must include started_at"):
            validate_task(make_task(status="running", result=None))

    def test_plan_result_is_normalized(self) -> None:
        task = validate_task(
            make_task(
                type="plan",
                payload=make_plan_payload("build feature"),
                result={"subtasks": ["task-a", "task-b"], "raw_plan": ""},
            )
        )

        self.assertEqual(task["type"], "plan")
        self.assertEqual(task["result"]["subtasks"], ["task-a", "task-b"])
        self.assertEqual(task["result"]["raw_plan"], "")

    def test_code_skipped_result_requires_reason(self) -> None:
        task = validate_task(
            make_task(
                result={"skipped": "workspace/project/build_feature.py", "reason": "file already exists"},
            )
        )

        self.assertEqual(task["result"]["reason"], "file already exists")

    def test_payload_must_be_non_empty_string(self) -> None:
        with self.assertRaisesRegex(TaskValidationError, "payload.goal must not be empty"):
            validate_task(make_task(payload={"goal": ""}))


if __name__ == "__main__":
    unittest.main()
