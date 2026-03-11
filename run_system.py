from __future__ import annotations

import multiprocessing as mp
import os
import signal
import time

from coder_agent import CoderAgent
from planner_agent import PlannerAgent
from research_agent import ResearchAgent
from reviewer_agent import ReviewerAgent
from task_queue import create_task, ensure_workspace, log_event
from watchdog_agent import WatchdogAgent


class LeadAgent:
    def __init__(self, root: str) -> None:
        self.root = root
        self.name = "lead-agent"

    def loop(self) -> None:
        task_dir = ensure_workspace(self.root) / "queue/tasks"
        result_dir = ensure_workspace(self.root) / "queue/results"
        # Seed the system exactly once when the workspace is empty.
        if not any(task_dir.glob("*.json")) and not any(result_dir.glob("*.json")):
            task = create_task(
                self.root,
                "plan",
                os.getenv("SYSTEM_GOAL", "implement a minimal hello world service"),
            )
            log_event(self.root, self.name, "task_created", task["id"])
        log_event(self.root, self.name, "agent_started")
        while True:
            time.sleep(5)


def _run_agent(agent_cls, root: str) -> None:
    # Worker processes instantiate their own agent objects after fork/spawn.
    agent_cls(root).loop()


def main() -> None:
    root = os.getenv("AGENT_WORKSPACE", "workspace")
    ensure_workspace(root)
    agents = [
        ("lead", LeadAgent),
        ("planner", PlannerAgent),
        ("research", ResearchAgent),
        ("coder", CoderAgent),
        ("reviewer", ReviewerAgent),
        ("watchdog", WatchdogAgent),
    ]
    # Each role lives in its own process so failures stay isolated.
    procs = [mp.Process(name=name, target=_run_agent, args=(cls, root), daemon=True) for name, cls in agents]
    for proc in procs:
        proc.start()
    print(f"system started with {len(procs)} agents, workspace={root}")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        for proc in procs:
            proc.terminate()
        for proc in procs:
            proc.join(timeout=3)


if __name__ == "__main__":
    # Convert SIGTERM into the same shutdown path used for Ctrl+C.
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    main()
