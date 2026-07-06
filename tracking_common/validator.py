from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class ValidationIssue:
    code: str
    message: str
    field: str | None = None


@dataclass
class ValidationResult:
    passed: bool
    status: str
    expected_count: int
    actual_count: int
    matched_events: list[dict[str, Any]] = field(default_factory=list)
    issues: list[ValidationIssue] = field(default_factory=list)

    @property
    def json_text(self) -> str:
        return json.dumps(self.matched_events, ensure_ascii=False, indent=2)

    def summary(self) -> str:
        if self.passed:
            return "通过"
        codes = ",".join(i.code for i in self.issues) or self.status
        return f"未通过({codes})"


def _get_field_value(event: dict[str, Any], field_name: str) -> Any:
    if field_name in event:
        return event[field_name]
    props = event.get("properties") or event.get("params") or event.get("ext") or {}
    if isinstance(props, dict) and field_name in props:
        return props[field_name]
    return None


def _parse_ts(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        ts = float(value)
        return ts / 1000 if ts > 1_000_000_000_000 else ts
    if isinstance(value, str):
        text = value.strip()
        if text.isdigit():
            ts = float(text)
            return ts / 1000 if ts > 1_000_000_000_000 else ts
        for fmt in (
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%dT%H:%M:%SZ",
        ):
            try:
                return datetime.strptime(text.replace("Z", ""), fmt.replace("Z", "")).timestamp()
            except ValueError:
                continue
    return None


def filter_events_in_window(
    events: list[dict[str, Any]],
    *,
    start_ts: float,
    end_ts: float,
    device_id: str | None = None,
    app_version: str | None = None,
) -> list[dict[str, Any]]:
    matched: list[dict[str, Any]] = []
    for event in events:
        ts = _parse_ts(event.get("timestamp") or event.get("ts") or event.get("time"))
        if ts is None or ts < start_ts or ts > end_ts:
            continue
        if device_id:
            event_device = event.get("device_id") or event.get("deviceId") or event.get("did")
            if event_device and str(event_device) != str(device_id):
                continue
        if app_version:
            event_version = event.get("app_version") or event.get("appVersion") or event.get("version")
            if event_version and str(event_version) != str(app_version):
                continue
        matched.append(event)
    return matched


def validate_tracking_event(
    events: list[dict[str, Any]],
    *,
    event_name: str,
    expected_count: int = 1,
    key_fields: list[str] | None = None,
    expected_field_values: dict[str, Any] | None = None,
    start_ts: float | None = None,
    end_ts: float | None = None,
    device_id: str | None = None,
    app_version: str | None = None,
) -> ValidationResult:
    key_fields = key_fields or []
    expected_field_values = expected_field_values or {}

    scoped = list(events)
    if start_ts is not None and end_ts is not None:
        scoped = filter_events_in_window(
            scoped,
            start_ts=start_ts,
            end_ts=end_ts,
            device_id=device_id,
            app_version=app_version,
        )

    matched = [
        e
        for e in scoped
        if str(e.get("event_name") or e.get("event") or e.get("eid") or "") == event_name
    ]
    issues: list[ValidationIssue] = []

    if not matched:
        return ValidationResult(
            passed=False,
            status="fail_no_event",
            expected_count=expected_count,
            actual_count=0,
            matched_events=[],
            issues=[ValidationIssue("NO_EVENT", f"时间窗内未找到事件 {event_name}")],
        )

    actual_count = len(matched)
    if actual_count < expected_count:
        issues.append(
            ValidationIssue(
                "UNDER_REPORT",
                f"少报：预期 {expected_count} 次，实际 {actual_count} 次",
            )
        )
    elif actual_count > expected_count:
        issues.append(
            ValidationIssue(
                "OVER_REPORT",
                f"多报：预期 {expected_count} 次，实际 {actual_count} 次（点击一次上报两次视为 Bug）",
            )
        )

    for field_name in key_fields:
        for idx, event in enumerate(matched, start=1):
            value = _get_field_value(event, field_name)
            if value in (None, ""):
                issues.append(
                    ValidationIssue(
                        "MISSING_FIELD",
                        f"第 {idx} 条事件缺少关键字段 {field_name}",
                        field=field_name,
                    )
                )

    for field_name, expected_value in expected_field_values.items():
        for idx, event in enumerate(matched, start=1):
            actual = _get_field_value(event, field_name)
            if str(actual) != str(expected_value):
                issues.append(
                    ValidationIssue(
                        "WRONG_FIELD",
                        f"第 {idx} 条事件字段 {field_name} 期望 {expected_value}，实际 {actual}",
                        field=field_name,
                    )
                )

    passed = not issues
    status = "pass" if passed else (
        "fail_duplicate" if actual_count > expected_count else "fail_validation"
    )
    return ValidationResult(
        passed=passed,
        status=status,
        expected_count=expected_count,
        actual_count=actual_count,
        matched_events=matched,
        issues=issues,
    )
