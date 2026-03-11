from __future__ import annotations

import unittest

from core.task_migrations import CURRENT_SCHEMA_VERSION, migrate_task


class TaskMigrationTests(unittest.TestCase):
    def test_migrate_v1_string_plan_payload(self) -> None:
        migrated = migrate_task(
            {
                "id": "task-1",
                "type": "plan",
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
        )

        self.assertEqual(migrated["schema_version"], CURRENT_SCHEMA_VERSION)
        self.assertEqual(migrated["payload"]["goal"], "build feature")
        self.assertEqual(migrated["payload"]["constraints"], [])

    def test_reject_future_schema_version(self) -> None:
        with self.assertRaisesRegex(ValueError, "unsupported future schema_version"):
            migrate_task({"schema_version": CURRENT_SCHEMA_VERSION + 1})


if __name__ == "__main__":
    unittest.main()
