from __future__ import annotations

import json
import time
import traceback
from abc import ABC, abstractmethod
from pathlib import Path

from llm_adapter import LLM
from task_queue import claim_task, load_task, log_event, release_task, update_task


class AgentBase(ABC):
    def __init__(self, name: str, task_type: str, root: str | Path = "workspace", poll_interval: float = 1.0):
        self.name = name
        self.task_type = task_type
        self.root = Path(root)
        self.poll_interval = poll_interval
        self.llm = LLM()

    def can_handle(self, task: dict) -> bool:
        return task.get("type") == self.task_type

    @abstractmethod
    def run_task(self, task: dict):
        raise NotImplementedError

    def loop(self) -> None:
        # All concrete agents share the same polling, claim, retry, and logging behavior.
        log_event(self.root, self.name, "agent_started")
        while True:
            lock_path = claim_task(self.root, self.task_type, self.name)
            if not lock_path:
                time.sleep(self.poll_interval)
                continue
            task = load_task(lock_path)
            try:
                if not self.can_handle(task):
                    release_task(self.root, lock_path, "failed", error="unsupported task type")
                    continue
                log_event(self.root, self.name, "task_started", task["id"])
                result = self.run_task(task)
                release_task(self.root, lock_path, "done", result=result)
                log_event(self.root, self.name, "task_done", task["id"])
            except Exception as exc:  # noqa: BLE001
                retries = int(task.get("retries", 0)) + 1
                status = "failed" if retries > int(task.get("max_retries", 3)) else "retry"
                # Errors are serialized into the task result so postmortem inspection is easy.
                release_task(
                    self.root,
                    lock_path,
                    status,
                    error=json.dumps(
                        {
                            "message": str(exc),
                            "traceback": traceback.format_exc(limit=5),
                            "retries": retries,
                        }
                    ),
                )
                if status == "retry":
                    # `release_task` writes the retry task back; then we increment the retry counter.
                    path = self.root / "queue/tasks" / f"{task['id']}.json"
                    update_task(path, retries=retries)
                log_event(self.root, self.name, f"task_{status}", task["id"], reason=str(exc))
