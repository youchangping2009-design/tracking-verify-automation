from __future__ import annotations

import json
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import Any

import requests

from tracking_common.config import AppConfig, LogQueryConfig


class LogQueryClient(ABC):
    @abstractmethod
    def query_events(
        self,
        *,
        event_name: str,
        device_id: str | None,
        app_version: str | None,
        start_time: datetime,
        end_time: datetime,
    ) -> list[dict[str, Any]]:
        raise NotImplementedError


class FileLogQueryClient(LogQueryClient):
    """从本地 JSON 文件读取日志，便于离线演示与单元测试。"""

    def __init__(self, file_path: str | Path):
        self.file_path = Path(file_path)

    def query_events(
        self,
        *,
        event_name: str,
        device_id: str | None,
        app_version: str | None,
        start_time: datetime,
        end_time: datetime,
    ) -> list[dict[str, Any]]:
        if not self.file_path.exists():
            return []
        with self.file_path.open("r", encoding="utf-8") as f:
            payload = json.load(f)
        events = payload if isinstance(payload, list) else payload.get("events", [])
        start_ts = start_time.timestamp()
        end_ts = end_time.timestamp()

        result: list[dict[str, Any]] = []
        for event in events:
            name = str(event.get("event_name") or event.get("event") or event.get("eid") or "")
            if event_name and name != event_name:
                continue
            ts_raw = event.get("timestamp") or event.get("ts") or event.get("time")
            if ts_raw is None:
                continue
            ts = float(ts_raw)
            if ts > 1_000_000_000_000:
                ts /= 1000
            if ts < start_ts or ts > end_ts:
                continue
            if device_id:
                did = event.get("device_id") or event.get("deviceId")
                if did and str(did) != str(device_id):
                    continue
            if app_version:
                ver = event.get("app_version") or event.get("appVersion")
                if ver and str(ver) != str(app_version):
                    continue
            result.append(event)
        return result


class HttpLogQueryClient(LogQueryClient):
    """HTTP 日志平台适配器，可按实际 API 调整 query 参数。"""

    def __init__(self, config: LogQueryConfig):
        self.config = config

    def query_events(
        self,
        *,
        event_name: str,
        device_id: str | None,
        app_version: str | None,
        start_time: datetime,
        end_time: datetime,
    ) -> list[dict[str, Any]]:
        if not self.config.http_base_url:
            raise ValueError("log_query.http.base_url 未配置")

        params = {
            "event_name": event_name,
            "start_time": int(start_time.timestamp() * 1000),
            "end_time": int(end_time.timestamp() * 1000),
        }
        if device_id:
            params["device_id"] = device_id
        if app_version:
            params["app_version"] = app_version

        headers = {}
        if self.config.http_api_key:
            headers["Authorization"] = f"Bearer {self.config.http_api_key}"

        resp = requests.get(
            self.config.http_base_url,
            params=params,
            headers=headers,
            timeout=self.config.http_timeout_sec,
        )
        resp.raise_for_status()
        data = resp.json()
        if isinstance(data, list):
            return data
        return data.get("events") or data.get("data") or []


def build_log_client(config: AppConfig) -> LogQueryClient:
    if config.log_query.adapter == "http":
        return HttpLogQueryClient(config.log_query)
    return FileLogQueryClient(config.log_query.file_path)
