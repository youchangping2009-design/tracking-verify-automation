from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

import requests

from tracking_common.config import BugFilerConfig
from tracking_common.validator import ValidationResult
from tracking_common.workbook import TrackingRow


@dataclass
class BugTicket:
    tracking_id: str
    title: str
    description: str
    platform: str
    ticket_id: str


class BugFiler(ABC):
    @abstractmethod
    def create_bug(self, row: TrackingRow, result: ValidationResult, platform: str) -> BugTicket:
        raise NotImplementedError


class MockBugFiler(BugFiler):
    _counter = 1000

    def create_bug(self, row: TrackingRow, result: ValidationResult, platform: str) -> BugTicket:
        MockBugFiler._counter += 1
        ticket_id = f"MOCK-{MockBugFiler._counter}"
        issue_lines = "\n".join(f"- [{i.code}] {i.message}" for i in result.issues)
        description = (
            f"埋点编号: {row.tracking_id}\n"
            f"平台: {platform}\n"
            f"页面路径: {row.operation_path}\n"
            f"事件名: {row.event_name}\n"
            f"验证说明: {row.verify_note}\n"
            f"判定结果: {result.summary()}\n"
            f"问题明细:\n{issue_lines or '- 未通过'}\n\n"
            f"完整 JSON:\n{result.json_text}"
        )
        return BugTicket(
            tracking_id=row.tracking_id,
            title=f"[{platform}] 埋点未通过 {row.tracking_id} {row.event_name}",
            description=description,
            platform=platform,
            ticket_id=ticket_id,
        )


class YunxiaoBugFiler(BugFiler):
    """云效 DevOps 缺陷提单适配器（需按组织实际 API 微调）。"""

    def __init__(self, config: BugFilerConfig):
        self.config = config

    def create_bug(self, row: TrackingRow, result: ValidationResult, platform: str) -> BugTicket:
        if not self.config.yunxiao_token:
            raise ValueError("bug_filer.yunxiao.token 未配置")

        issue_lines = "\n".join(f"- [{i.code}] {i.message}" for i in result.issues)
        body = {
            "subject": f"[{platform}] 埋点未通过 {row.tracking_id} {row.event_name}",
            "description": (
                f"埋点编号: {row.tracking_id}\n"
                f"操作路径: {row.operation_path}\n"
                f"事件: {row.event_name}\n"
                f"问题:\n{issue_lines}\n\n"
                f"JSON:\n{result.json_text}"
            ),
            "assignedTo": "",
            "workitemType": "Bug",
        }
        url = (
            f"{self.config.yunxiao_base_url.rstrip('/')}/organization/"
            f"{self.config.yunxiao_organization_id}/project/"
            f"{self.config.yunxiao_project_id}/workitems"
        )
        headers = {
            "Authorization": f"Bearer {self.config.yunxiao_token}",
            "Content-Type": "application/json",
        }
        resp = requests.post(url, json=body, headers=headers, timeout=30)
        resp.raise_for_status()
        data: dict[str, Any] = resp.json()
        ticket_id = str(data.get("id") or data.get("workitemId") or "UNKNOWN")
        return BugTicket(
            tracking_id=row.tracking_id,
            title=body["subject"],
            description=body["description"],
            platform=platform,
            ticket_id=ticket_id,
        )


def build_bug_filer(config: BugFilerConfig) -> BugFiler:
    if config.adapter == "yunxiao":
        return YunxiaoBugFiler(config)
    return MockBugFiler()
