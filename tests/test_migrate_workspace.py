from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts.migrate_workspace import migrate_workspace


class MigrateWorkspaceTests(unittest.TestCase):
    def test_check_mode_reports_changes_without_rewriting(self) -> None:
        root = Path(tempfile.mkdtemp())
        task_dir = root / "queue/tasks"
        task_dir.mkdir(parents=True, exist_ok=True)
        path = task_dir / "legacy.json"
        path.write_text(
            json.dumps(
                {
                    "id": "task-1",
                    "type": "code",
                    "payload": "legacy goal",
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

        scanned, changed = migrate_workspace(root, apply_changes=False)

        self.assertEqual((scanned, changed), (1, 1))
        on_disk = json.loads(path.read_text(encoding="utf-8"))
        self.assertNotIn("schema_version", on_disk)

    def test_apply_mode_rewrites_legacy_tasks(self) -> None:
        root = Path(tempfile.mkdtemp())
        task_dir = root / "queue/tasks"
        task_dir.mkdir(parents=True, exist_ok=True)
        path = task_dir / "legacy.json"
        path.write_text(
            json.dumps(
                {
                    "id": "task-1",
                    "type": "plan",
                    "payload": "legacy goal",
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

        scanned, changed = migrate_workspace(root, apply_changes=True)

        self.assertEqual((scanned, changed), (1, 1))
        on_disk = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(on_disk["schema_version"], 2)
        self.assertEqual(on_disk["payload"]["goal"], "legacy goal")


if __name__ == "__main__":
    unittest.main()
