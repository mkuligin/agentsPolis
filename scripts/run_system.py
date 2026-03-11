from __future__ import annotations

import multiprocessing as mp
import os
import signal
import time

from agents.coder_agent import CoderAgent
from agents.planner_agent import PlannerAgent
from agents.research_agent import ResearchAgent
from agents.reviewer_agent import ReviewerAgent
from agents.watchdog_agent import WatchdogAgent
from core.task_payloads import make_plan_payload
from core.task_queue import create_task, ensure_workspace, log_event


class LeadAgent:
    def __init__(self, root: str) -> None:
        self.root = root
        self.name = "lead-agent"

    def loop(self) -> None:
        task_dir = ensure_workspace(self.root) / "queue/tasks"
        result_dir = ensure_workspace(self.root) / "queue/results"
        if not any(task_dir.glob("*.json")) and not any(result_dir.glob("*.json")):
            task = create_task(
                self.root,
                "plan",
                make_plan_payload(os.getenv("SYSTEM_GOAL", "implement a minimal hello world service")),
            )
            log_event(self.root, self.name, "task_created", task["id"])
        log_event(self.root, self.name, "agent_started")
        while True:
            time.sleep(5)


def _run_agent(agent_cls, root: str) -> None:
    agent_cls(root).loop()


def _start_process(name: str, agent_cls, root: str) -> mp.Process:
    proc = mp.Process(name=name, target=_run_agent, args=(agent_cls, root), daemon=True)
    proc.start()
    return proc


def main() -> None:
    root = os.getenv("AGENT_WORKSPACE", "workspace")
    ensure_workspace(root)
    agent_specs = [
        ("lead", LeadAgent),
        ("planner", PlannerAgent),
        ("research", ResearchAgent),
        ("coder", CoderAgent),
        ("reviewer", ReviewerAgent),
        ("watchdog", WatchdogAgent),
    ]
    procs = {name: _start_process(name, cls, root) for name, cls in agent_specs}
    print(f"system started with {len(procs)} agents, workspace={root}")
    try:
        while True:
            time.sleep(1)
            for name, cls in agent_specs:
                proc = procs[name]
                if proc.is_alive():
                    continue
                log_event(root, "system", "agent_exited", agent_name=name, exitcode=str(proc.exitcode))
                procs[name] = _start_process(name, cls, root)
                log_event(root, "system", "agent_restarted", agent_name=name, pid=str(procs[name].pid))
    except KeyboardInterrupt:
        pass
    finally:
        for proc in procs.values():
            proc.terminate()
        for proc in procs.values():
            proc.join(timeout=3)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    main()
