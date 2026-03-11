from __future__ import annotations

import time

from core.task_queue import log_event, restart_expired_tasks


class WatchdogAgent:
    def __init__(self, root: str = "workspace", poll_interval: float = 2.0) -> None:
        self.root = root
        self.poll_interval = poll_interval
        self.name = "watchdog-agent"

    def loop(self) -> None:
        # The watchdog does not consume normal tasks; it only repairs queue state.
        log_event(self.root, self.name, "agent_started")
        while True:
            restarted = restart_expired_tasks(self.root, self.name)
            if restarted:
                log_event(self.root, self.name, "watchdog_cycle", task_id=",".join(restarted))
            time.sleep(self.poll_interval)
