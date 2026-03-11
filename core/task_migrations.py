from __future__ import annotations

from copy import deepcopy
from typing import Any, Mapping

from core.task_payloads import make_code_payload, make_plan_payload, make_research_payload, make_review_payload


CURRENT_SCHEMA_VERSION = 2


def _clone_task(raw: Mapping[str, Any]) -> dict[str, Any]:
    return deepcopy(dict(raw))


def _version(raw: Mapping[str, Any]) -> int:
    value = raw.get("schema_version", 1)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("schema_version must be an integer")
    if value < 1:
        raise ValueError("schema_version must be >= 1")
    return value


def _migrate_v1_to_v2(raw: Mapping[str, Any]) -> dict[str, Any]:
    task = _clone_task(raw)
    task_type = task.get("type")
    payload = task.get("payload")

    if task_type == "plan" and isinstance(payload, str):
        task["payload"] = make_plan_payload(payload)
    elif task_type == "research" and isinstance(payload, str):
        task["payload"] = make_research_payload(payload)
    elif task_type == "code" and isinstance(payload, str):
        task["payload"] = make_code_payload(payload)
    elif task_type == "review" and isinstance(payload, str):
        task["payload"] = make_review_payload(payload)
    elif task_type == "review" and isinstance(payload, Mapping):
        files = payload.get("files", [])
        focus = payload.get("focus", [])
        task["payload"] = make_review_payload(str(payload.get("goal", "")), files=[str(item) for item in files], focus=[str(item) for item in focus] or None)

    task["schema_version"] = 2
    return task


def migrate_task(raw: Mapping[str, Any]) -> dict[str, Any]:
    task = _clone_task(raw)
    version = _version(task)
    while version < CURRENT_SCHEMA_VERSION:
        if version == 1:
            task = _migrate_v1_to_v2(task)
        else:
            raise ValueError(f"unsupported migration from schema_version={version}")
        version = _version(task)
    if version > CURRENT_SCHEMA_VERSION:
        raise ValueError(f"unsupported future schema_version={version}")
    task["schema_version"] = CURRENT_SCHEMA_VERSION
    return task
