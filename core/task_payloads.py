from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping


def make_plan_payload(goal: str, constraints: list[str] | None = None) -> dict[str, Any]:
    return {
        "goal": goal,
        "constraints": constraints or [],
    }


def make_research_payload(topic: str, *, goal: str = "") -> dict[str, Any]:
    payload = {"topic": topic}
    if goal:
        payload["goal"] = goal
    return payload


def make_code_payload(goal: str, *, target_file: str = "", context: str = "") -> dict[str, Any]:
    payload = {"goal": goal}
    if target_file:
        payload["target_file"] = target_file
    if context:
        payload["context"] = context
    return payload


def make_review_payload(goal: str, *, files: list[str] | None = None, focus: list[str] | None = None) -> dict[str, Any]:
    return {
        "goal": goal,
        "files": files or [],
        "focus": focus or ["bugs", "correctness", "tests"],
    }


def plan_goal(payload: Mapping[str, Any]) -> str:
    return str(payload["goal"])


def research_topic(payload: Mapping[str, Any]) -> str:
    return str(payload["topic"])


def code_goal(payload: Mapping[str, Any]) -> str:
    return str(payload["goal"])


def code_target_file(payload: Mapping[str, Any]) -> str:
    return str(payload.get("target_file", ""))


def review_goal(payload: Mapping[str, Any]) -> str:
    return str(payload["goal"])


def review_files(payload: Mapping[str, Any]) -> list[str]:
    return [str(item) for item in payload.get("files", [])]


def normalize_subtask_payload(task_type: str, payload: Any, parent_payload: Mapping[str, Any]) -> dict[str, Any]:
    if task_type == "research":
        if isinstance(payload, Mapping):
            return make_research_payload(str(payload.get("topic", payload.get("goal", plan_goal(parent_payload)))), goal=plan_goal(parent_payload))
        return make_research_payload(str(payload), goal=plan_goal(parent_payload))
    if task_type == "code":
        if isinstance(payload, Mapping):
            return make_code_payload(
                str(payload.get("goal", payload.get("topic", plan_goal(parent_payload)))),
                target_file=str(payload.get("target_file", "")),
                context=str(payload.get("context", "")),
            )
        return make_code_payload(str(payload))
    if task_type == "review":
        files = payload.get("files", []) if isinstance(payload, Mapping) else []
        focus = payload.get("focus", []) if isinstance(payload, Mapping) else []
        goal = payload.get("goal", plan_goal(parent_payload)) if isinstance(payload, Mapping) else str(payload)
        return make_review_payload(str(goal), files=[str(item) for item in files], focus=[str(item) for item in focus] or None)
    if task_type == "plan":
        if isinstance(payload, Mapping):
            return make_plan_payload(str(payload.get("goal", "")), constraints=[str(item) for item in payload.get("constraints", [])])
        return make_plan_payload(str(payload))
    raise ValueError(f"unsupported task type: {task_type}")


def default_code_path(goal: str) -> str:
    slug = "".join(ch.lower() if ch.isalnum() else "_" for ch in goal)
    slug = "_".join(part for part in slug.split("_") if part) or "generated"
    return str(Path("workspace") / "project" / f"{slug[:50]}.py")
