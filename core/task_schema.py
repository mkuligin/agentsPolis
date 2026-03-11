from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Mapping

from core.task_migrations import CURRENT_SCHEMA_VERSION


TASK_STATUSES = {"new", "running", "retry", "done", "failed"}
TASK_TYPES = {"plan", "research", "code", "review"}


class TaskValidationError(ValueError):
    pass


def _require_str(value: Any, field: str, *, allow_empty: bool = False) -> str:
    if not isinstance(value, str):
        raise TaskValidationError(f"{field} must be a string")
    if not allow_empty and not value.strip():
        raise TaskValidationError(f"{field} must not be empty")
    return value


def _require_int(value: Any, field: str, *, minimum: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TaskValidationError(f"{field} must be an integer")
    if minimum is not None and value < minimum:
        raise TaskValidationError(f"{field} must be >= {minimum}")
    return value


def _require_number(value: Any, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TaskValidationError(f"{field} must be a number")
    return float(value)


def _require_mapping(value: Any, field: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise TaskValidationError(f"{field} must be an object")
    return value


def _require_string_list(value: Any, field: str) -> list[str]:
    if not isinstance(value, list):
        raise TaskValidationError(f"{field} must be a list")
    out: list[str] = []
    for index, item in enumerate(value):
        out.append(_require_str(item, f"{field}[{index}]"))
    return out


def _require_string_mapping(value: Any, field: str) -> dict[str, Any]:
    data = _require_mapping(value, field)
    return dict(data)


def _validate_plan_payload(payload: Any) -> dict[str, Any]:
    data = _require_string_mapping(payload, "payload")
    return {
        "goal": _require_str(data.get("goal"), "payload.goal"),
        "constraints": _require_string_list(data.get("constraints", []), "payload.constraints"),
    }


def _validate_research_payload(payload: Any) -> dict[str, Any]:
    data = _require_string_mapping(payload, "payload")
    normalized = {
        "topic": _require_str(data.get("topic"), "payload.topic"),
    }
    if "goal" in data:
        normalized["goal"] = _require_str(data.get("goal"), "payload.goal")
    return normalized


def _validate_code_payload(payload: Any) -> dict[str, Any]:
    data = _require_string_mapping(payload, "payload")
    normalized = {
        "goal": _require_str(data.get("goal"), "payload.goal"),
    }
    if "target_file" in data:
        normalized["target_file"] = _require_str(data.get("target_file"), "payload.target_file")
    if "context" in data:
        normalized["context"] = _require_str(data.get("context"), "payload.context", allow_empty=True)
    return normalized


def _validate_review_payload(payload: Any) -> dict[str, Any]:
    data = _require_string_mapping(payload, "payload")
    return {
        "goal": _require_str(data.get("goal"), "payload.goal"),
        "files": _require_string_list(data.get("files", []), "payload.files"),
        "focus": _require_string_list(data.get("focus", []), "payload.focus"),
    }


def _validate_plan_result(result: Any) -> dict[str, Any]:
    data = _require_mapping(result, "result")
    return {
        "subtasks": _require_string_list(data.get("subtasks"), "result.subtasks"),
        "raw_plan": _require_str(data.get("raw_plan"), "result.raw_plan", allow_empty=True),
    }


def _validate_research_result(result: Any) -> dict[str, Any]:
    data = _require_mapping(result, "result")
    return {
        "summary_file": _require_str(data.get("summary_file"), "result.summary_file"),
        "created_task": _require_str(data.get("created_task", ""), "result.created_task", allow_empty=True),
    }


def _validate_code_result(result: Any) -> dict[str, Any]:
    data = _require_mapping(result, "result")
    review_task = _require_str(data.get("review_task", ""), "result.review_task", allow_empty=True)
    if "file" in data:
        return {
            "file": _require_str(data.get("file"), "result.file"),
            "review_task": review_task,
        }
    if "skipped" in data:
        normalized = {
            "skipped": _require_str(data.get("skipped"), "result.skipped"),
            "reason": _require_str(data.get("reason"), "result.reason"),
            "review_task": review_task,
        }
        return normalized
    raise TaskValidationError("code result must include file or skipped")


def _validate_review_result(result: Any) -> dict[str, Any]:
    data = _require_mapping(result, "result")
    return {
        "review_file": _require_str(data.get("review_file"), "result.review_file"),
    }


def _validate_result(task_type: str, result: Any) -> Any:
    validators = {
        "plan": _validate_plan_result,
        "research": _validate_research_result,
        "code": _validate_code_result,
        "review": _validate_review_result,
    }
    return validators[task_type](result)


def _validate_payload(task_type: str, payload: Any) -> dict[str, Any]:
    validators = {
        "plan": _validate_plan_payload,
        "research": _validate_research_payload,
        "code": _validate_code_payload,
        "review": _validate_review_payload,
    }
    return validators[task_type](payload)


@dataclass(slots=True)
class TaskRecord:
    schema_version: int
    id: str
    type: str
    payload: dict[str, Any]
    status: str
    depth: int
    retries: int
    max_retries: int
    ttl: int
    parent_id: str
    created_at: float
    updated_at: float
    started_at: float | None = None
    worker: str | None = None
    result: Any = None
    error: str | None = None

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> "TaskRecord":
        if not isinstance(raw, Mapping):
            raise TaskValidationError("task must be a JSON object")
        task_type = _require_str(raw.get("type"), "type")
        if task_type not in TASK_TYPES:
            raise TaskValidationError(f"type must be one of {sorted(TASK_TYPES)}")
        status = _require_str(raw.get("status"), "status")
        if status not in TASK_STATUSES:
            raise TaskValidationError(f"status must be one of {sorted(TASK_STATUSES)}")
        started_at = raw.get("started_at")
        worker = raw.get("worker")
        error = raw.get("error")
        result = raw.get("result")
        if started_at is not None:
            started_at = _require_number(started_at, "started_at")
        if worker is not None:
            worker = _require_str(worker, "worker")
        if error is not None:
            error = _require_str(error, "error", allow_empty=True)
        if status == "done":
            if result is None:
                raise TaskValidationError("done task must include result")
            result = _validate_result(task_type, result)
        if status in {"retry", "failed"} and error is None:
            raise TaskValidationError(f"{status} task must include error")
        record = cls(
            schema_version=_require_int(raw.get("schema_version"), "schema_version", minimum=1),
            id=_require_str(raw.get("id"), "id"),
            type=task_type,
            payload=_validate_payload(task_type, raw.get("payload")),
            status=status,
            depth=_require_int(raw.get("depth"), "depth", minimum=0),
            retries=_require_int(raw.get("retries"), "retries", minimum=0),
            max_retries=_require_int(raw.get("max_retries"), "max_retries", minimum=0),
            ttl=_require_int(raw.get("ttl"), "ttl", minimum=1),
            parent_id=_require_str(raw.get("parent_id", ""), "parent_id", allow_empty=True),
            created_at=_require_number(raw.get("created_at"), "created_at"),
            updated_at=_require_number(raw.get("updated_at"), "updated_at"),
            started_at=started_at,
            worker=worker,
            result=result,
            error=error,
        )
        if record.schema_version != CURRENT_SCHEMA_VERSION:
            raise TaskValidationError(
                f"schema_version must be {CURRENT_SCHEMA_VERSION} after migration"
            )
        if record.retries > record.max_retries + 1:
            raise TaskValidationError("retries exceeds supported range")
        if record.status == "running" and record.started_at is None:
            raise TaskValidationError("running task must include started_at")
        return record

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        return {key: value for key, value in data.items() if value is not None}


def validate_task(raw: Mapping[str, Any]) -> dict[str, Any]:
    return TaskRecord.from_dict(raw).to_dict()
