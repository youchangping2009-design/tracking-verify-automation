from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from tracking_common.config import AppConfig, LogQueryConfig, VerificationConfig
from tracking_common.validator import validate_tracking_event
from tracking_common.verify_runner import TrackingVerifier
from tracking_common.workbook import csv_to_tracking_workbook, read_workbook_rows


FIXTURES = Path(__file__).parent / "fixtures"
SAMPLE_TRIGGER = datetime.fromtimestamp(1751772003)


@pytest.fixture()
def workbook_path(tmp_path: Path) -> Path:
    output = tmp_path / "执行表.xlsx"
    csv_to_tracking_workbook(FIXTURES / "sample_tracking.csv", output)
    return output


def test_csv_to_workbook_enriches_columns(workbook_path: Path):
    rows = read_workbook_rows(workbook_path)
    assert len(rows) == 4
    first = rows[0]
    assert first.tracking_id == "T001"
    assert "首页" in first.operation_path
    assert first.key_fields
    assert rows[2].pending_list  # T003 含待确认


def test_validate_detects_duplicate_click():
    events = [
        {
            "event_name": "goods_card_click",
            "timestamp": 1751772005,
            "properties": {"page_name": "首页", "from_nav": "home"},
        },
        {
            "event_name": "goods_card_click",
            "timestamp": 1751772005.2,
            "properties": {"page_name": "首页", "from_nav": "home"},
        },
    ]
    result = validate_tracking_event(
        events,
        event_name="goods_card_click",
        expected_count=1,
        key_fields=["page_name", "from_nav"],
        expected_field_values={"page_name": "首页", "from_nav": "home"},
    )
    assert not result.passed
    assert any(i.code == "OVER_REPORT" for i in result.issues)


def test_validate_passes_single_expose():
    events = [
        {
            "event_name": "goods_card_expose",
            "timestamp": 1751772000,
            "properties": {
                "page_name": "首页",
                "content_type": "goods",
            },
        }
    ]
    result = validate_tracking_event(
        events,
        event_name="goods_card_expose",
        expected_count=1,
        key_fields=["page_name", "content_type"],
        expected_field_values={"page_name": "首页", "content_type": "goods"},
    )
    assert result.passed


def test_verify_workbook_android_offline(workbook_path: Path):
    config = AppConfig(
        log_query=LogQueryConfig(
            adapter="file",
            file_path=str(FIXTURES / "sample_logs.json"),
        ),
        verification=VerificationConfig(time_window_before_sec=5, time_window_after_sec=5),
    )
    verifier = TrackingVerifier(config)
    report = verifier.verify_workbook(
        workbook_path,
        platform="android",
        tracking_ids=["T001", "T002"],
        manual=True,
        file_bug=False,
        dry_run=True,
        write_back=False,
        trigger_at=SAMPLE_TRIGGER,
    )
    assert report.total == 2
    assert report.passed == 1
    assert report.failed == 1
    failed = next(i for i in report.items if i.tracking_id == "T002")
    assert not failed.passed
    assert "OVER_REPORT" in failed.summary or "未通过" in failed.summary
