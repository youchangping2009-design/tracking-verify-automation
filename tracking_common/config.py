from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass
class LogQueryConfig:
    adapter: str = "file"
    file_path: str = "examples/sample_logs.json"
    http_base_url: str = ""
    http_api_key: str = ""
    http_timeout_sec: int = 30


@dataclass
class BugFilerConfig:
    adapter: str = "mock"
    yunxiao_base_url: str = ""
    yunxiao_organization_id: str = ""
    yunxiao_project_id: str = ""
    yunxiao_token: str = ""


@dataclass
class PlatformConfig:
    appium_server: str = "http://127.0.0.1:4723"
    app_package: str = ""
    app_activity: str = ""
    bundle_id: str = ""
    udid: str = "auto"
    adb_path: str = "adb"


@dataclass
class VerificationConfig:
    time_window_before_sec: int = 2
    time_window_after_sec: int = 10
    default_expected_count: int = 1


@dataclass
class WorkbookColumnConfig:
    android: str = "安卓测试结果"
    ios: str = "iOS测试结果"
    json: str = "黏贴json"
    bug_id: str = "Bug单号"


@dataclass
class AppConfig:
    log_query: LogQueryConfig = field(default_factory=LogQueryConfig)
    bug_filer: BugFilerConfig = field(default_factory=BugFilerConfig)
    android: PlatformConfig = field(default_factory=PlatformConfig)
    ios: PlatformConfig = field(default_factory=PlatformConfig)
    verification: VerificationConfig = field(default_factory=VerificationConfig)
    workbook: WorkbookColumnConfig = field(default_factory=WorkbookColumnConfig)


def _nested(data: dict[str, Any], *keys: str, default: Any = None) -> Any:
    cur: Any = data
    for key in keys:
        if not isinstance(cur, dict) or key not in cur:
            return default
        cur = cur[key]
    return cur


def load_config(path: str | Path | None = None) -> AppConfig:
    if path is None:
        path = Path("config/config.yaml")
    else:
        path = Path(path)

    if not path.exists():
        example = Path("config/config.example.yaml")
        if example.exists():
            path = example
        else:
            return AppConfig()

    with path.open("r", encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}

    log_http = _nested(raw, "log_query", "http", default={}) or {}
    bug_yx = _nested(raw, "bug_filer", "yunxiao", default={}) or {}
    android_raw = _nested(raw, "android", default={}) or {}
    ios_raw = _nested(raw, "ios", default={}) or {}
    verify_raw = _nested(raw, "verification", default={}) or {}
    wb_raw = _nested(raw, "workbook", "result_columns", default={}) or {}

    return AppConfig(
        log_query=LogQueryConfig(
            adapter=_nested(raw, "log_query", "adapter", default="file"),
            file_path=_nested(raw, "log_query", "file_path", default="examples/sample_logs.json"),
            http_base_url=log_http.get("base_url", ""),
            http_api_key=log_http.get("api_key", ""),
            http_timeout_sec=int(log_http.get("timeout_sec", 30)),
        ),
        bug_filer=BugFilerConfig(
            adapter=_nested(raw, "bug_filer", "adapter", default="mock"),
            yunxiao_base_url=bug_yx.get("base_url", ""),
            yunxiao_organization_id=bug_yx.get("organization_id", ""),
            yunxiao_project_id=bug_yx.get("project_id", ""),
            yunxiao_token=bug_yx.get("token", ""),
        ),
        android=PlatformConfig(
            appium_server=android_raw.get("appium_server", "http://127.0.0.1:4723"),
            app_package=android_raw.get("app_package", ""),
            app_activity=android_raw.get("app_activity", ""),
            adb_path=android_raw.get("adb_path", "adb"),
        ),
        ios=PlatformConfig(
            appium_server=ios_raw.get("appium_server", "http://127.0.0.1:4723"),
            bundle_id=ios_raw.get("bundle_id", ""),
            udid=ios_raw.get("udid", "auto"),
        ),
        verification=VerificationConfig(
            time_window_before_sec=int(verify_raw.get("time_window_before_sec", 2)),
            time_window_after_sec=int(verify_raw.get("time_window_after_sec", 10)),
            default_expected_count=int(verify_raw.get("default_expected_count", 1)),
        ),
        workbook=WorkbookColumnConfig(
            android=wb_raw.get("android", "安卓测试结果"),
            ios=wb_raw.get("ios", "iOS测试结果"),
            json=wb_raw.get("json", "黏贴json"),
            bug_id=wb_raw.get("bug_id", "Bug单号"),
        ),
    )
