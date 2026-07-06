#!/usr/bin/env python3
"""离线演示：CSV 整理 + Android 验证（使用 sample_logs.json）。"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tracking_common.config import AppConfig, LogQueryConfig, VerificationConfig
from tracking_common.verify_runner import TrackingVerifier
from tracking_common.workbook import csv_to_tracking_workbook

TRIGGER = datetime.fromtimestamp(1751772003)


def main() -> None:
    csv_path = ROOT / "examples" / "sample_tracking.csv"
    xlsx_path = ROOT / "examples" / "sample_tracking_执行表.xlsx"

    csv_to_tracking_workbook(csv_path, xlsx_path)
    print(f"[1/2] 已生成工作簿: {xlsx_path}")

    config = AppConfig(
        log_query=LogQueryConfig(adapter="file", file_path=str(ROOT / "examples" / "sample_logs.json")),
        verification=VerificationConfig(time_window_before_sec=5, time_window_after_sec=5),
    )
    verifier = TrackingVerifier(config)
    report = verifier.verify_workbook(
        xlsx_path,
        platform="android",
        tracking_ids=["T001", "T002"],
        file_bug=True,
        dry_run=False,
        trigger_at=TRIGGER,
    )
    print(f"[2/2] Android 验证完成: 通过 {report.passed} / 未通过 {report.failed}")
    for item in report.items:
        print(f"  - {item.tracking_id} {item.event_name}: {item.summary}")


if __name__ == "__main__":
    main()
