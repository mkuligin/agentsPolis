from __future__ import annotations

import json
import os
import time
import uuid
from pathlib import Path
from typing import Dict, Iterable, Optional

from core.task_migrations import CURRENT_SCHEMA_VERSION, migrate_task
from core.task_schema import TaskValidationError, validate_task


TASK_DIRS = [
    "queue/tasks",
    "queue/results",
    "memory/runtime",
    "memory/session",
    "memory/knowledge",
    "logs",
    "project",
    "agents",
]


def ensure_workspace(root: str | Path = "workspace") -> Path:
    # The whole system assumes this layout exists before any agent starts polling.
    base = Path(root)
    for rel in TASK_DIRS:
        (base / rel).mkdir(parents=True, exist_ok=True)
    return base


def _read_json(path: Path) -> Dict:
    with path.open("r", encoding="utf-8") as fh:
        raw = json.load(fh)
    migrated = migrate_task(raw)
    validated = validate_task(migrated)
    if validated != raw:
        if path.suffix == ".lock":
            _write_lock_json(path, validated)
        else:
            _write_json(path, validated)
    return validated


def _write_json(path: Path, data: Dict) -> None:
    # Write through a temp file so readers never observe a partially written task.
    normalized = validate_task(data)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(normalized, fh, indent=2, ensure_ascii=True)
    os.replace(tmp, path)


def _write_lock_json(path: Path, data: Dict) -> None:
    # After a task is renamed into `.lock`, this process owns the file and can update it in place.
    normalized = validate_task(data)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(normalized, fh, indent=2, ensure_ascii=True)


def log_event(root: str | Path, agent: str, event: str, task_id: str = "", **extra: str) -> None:
    ensure_workspace(root)
    row = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "agent": agent,
        "event": event,
        "task_id": task_id,
    }
    row.update(extra)
    path = Path(root) / "logs/events.jsonl"
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=True) + "\n")


def create_task(
    root: str | Path,
    task_type: str,
    payload,
    *,
    task_id: Optional[str] = None,
    depth: int = 0,
    retries: int = 0,
    max_retries: int = 3,
    ttl: int = 3600,
    parent_id: str = "",
) -> Dict:
    ensure_workspace(root)
    task = {
        "schema_version": CURRENT_SCHEMA_VERSION,
        "id": task_id or f"task-{uuid.uuid4().hex[:10]}",
        "type": task_type,
        "payload": payload,
        "status": "new",
        "depth": depth,
        "retries": retries,
        "max_retries": max_retries,
        "ttl": ttl,
        "parent_id": parent_id,
        "created_at": time.time(),
        "updated_at": time.time(),
    }
    _write_json(Path(root) / "queue/tasks" / f"{task['id']}.json", task)
    return task


def list_tasks(root: str | Path, include_locks: bool = False) -> Iterable[Path]:
    ensure_workspace(root)
    pattern = "*.lock" if include_locks else "*.json"
    yield from sorted((Path(root) / "queue/tasks").glob(pattern))


def iter_task_records(root: str | Path, include_results: bool = True) -> Iterable[Dict]:
    ensure_workspace(root)
    directories = [Path(root) / "queue/tasks"]
    if include_results:
        directories.append(Path(root) / "queue/results")
    for directory in directories:
        for path in sorted(directory.glob("*.json")):
            try:
                yield _read_json(path)
            except (OSError, json.JSONDecodeError, TaskValidationError):
                continue


def task_exists(
    root: str | Path,
    task_type: str,
    *,
    parent_id: str = "",
    payload=None,
    statuses: Optional[set[str]] = None,
) -> bool:
    for task in iter_task_records(root):
        if task.get("type") != task_type:
            continue
        if parent_id and task.get("parent_id") != parent_id:
            continue
        if payload is not None and task.get("payload") != payload:
            continue
        if statuses and task.get("status") not in statuses:
            continue
        return True
    return False


def claim_task(root: str | Path, task_type: str, agent: str) -> Optional[Path]:
    now = time.time()
    for path in list_tasks(root):
        try:
            task = _read_json(path)
        except (OSError, json.JSONDecodeError, TaskValidationError):
            continue
        if task.get("type") != task_type or task.get("status") not in {"new", "retry"}:
            continue
        lock_path = path.with_suffix(".lock")
        try:
            # Rename is the lock. Only one process can successfully move the file.
            os.replace(path, lock_path)
        except OSError:
            continue
        task["status"] = "running"
        task["worker"] = agent
        task["started_at"] = now
        task["updated_at"] = now
        _write_lock_json(lock_path, task)
        return lock_path
    return None


def load_task(path: str | Path) -> Dict:
    return _read_json(Path(path))


def update_task(path: str | Path, **changes) -> Dict:
    task_path = Path(path)
    task = _read_json(task_path)
    task.update(changes)
    task["updated_at"] = time.time()
    _write_json(task_path, task)
    return task


def release_task(
    root: str | Path,
    lock_path: str | Path,
    status: str,
    result=None,
    error: str = "",
    **changes,
) -> Path:
    task_path = Path(lock_path)
    task = _read_json(task_path)
    task.update(changes)
    task["status"] = status
    task["updated_at"] = time.time()
    if result is not None:
        task["result"] = result
    if error:
        task["error"] = error
    if status in {"done", "failed"}:
        # Terminal states are moved out of the hot queue into the results archive.
        dest = Path(root) / "queue/results" / f"{task['id']}.json"
        _write_json(dest, task)
        task_path.unlink(missing_ok=True)
        return dest
    dest = Path(root) / "queue/tasks" / f"{task['id']}.json"
    _write_json(dest, task)
    task_path.unlink(missing_ok=True)
    return dest


def spawn_subtasks(root: str | Path, parent: Dict, subtasks: Iterable[Dict]) -> list[Dict]:
    # Subtasks inherit retry/ttl defaults from the parent unless explicitly overridden.
    created = []
    for item in subtasks:
        created.append(
            create_task(
                root,
                item["type"],
                item.get("payload", ""),
                depth=int(parent.get("depth", 0)) + 1,
                max_retries=int(item.get("max_retries", parent.get("max_retries", 3))),
                ttl=int(item.get("ttl", parent.get("ttl", 3600))),
                parent_id=parent["id"],
            )
        )
    return created


def restart_expired_tasks(root: str | Path, agent: str = "watchdog") -> list[str]:
    restarted = []
    now = time.time()
    for lock_path in list_tasks(root, include_locks=True):
        try:
            task = _read_json(lock_path)
        except (OSError, json.JSONDecodeError, TaskValidationError):
            continue
        started = float(task.get("started_at", task.get("updated_at", now)))
        if task.get("status") != "running" or now - started <= float(task.get("ttl", 3600)):
            continue
        retries = int(task.get("retries", 0)) + 1
        if retries > int(task.get("max_retries", 3)):
            # Once the retry budget is exhausted, the watchdog turns the task terminal.
            release_task(root, lock_path, "failed", error="retry limit exceeded", retries=retries)
            log_event(root, agent, "task_failed", task["id"], reason="retry_limit")
        else:
            # Requeue by turning the lock file back into a normal task file.
            release_task(root, lock_path, "retry", error="ttl expired", retries=retries)
            log_event(root, agent, "task_requeued", task["id"], reason="ttl_expired")
            restarted.append(task["id"])
    return restarted
