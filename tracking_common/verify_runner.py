from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal

from tracking_common.bug_filer import BugFiler, build_bug_filer
from tracking_common.config import AppConfig, load_config
from tracking_common.device_android import AndroidDevice
from tracking_common.device_ios import IOSDevice
from tracking_common.log_query import build_log_client
from tracking_common.validator import ValidationResult, validate_tracking_event
from tracking_common.workbook import TrackingRow, read_workbook_rows, update_workbook_row


Platform = Literal["android", "ios"]


@dataclass
class VerifyItemResult:
    tracking_id: str
    event_name: str
    passed: bool
    summary: str
    validation: ValidationResult
    bug_id: str = ""


@dataclass
class VerifyRunReport:
    platform: Platform
    workbook_path: Path
    total: int
    passed: int
    failed: int
    skipped: int
    items: list[VerifyItemResult]


class TrackingVerifier:
    def __init__(self, config: AppConfig | None = None):
        self.config = config or load_config()
        self.log_client = build_log_client(self.config)
        self.bug_filer: BugFiler = build_bug_filer(self.config.bug_filer)

    def _get_device(self, platform: Platform):
        if platform == "android":
            return AndroidDevice(
                adb_path=self.config.android.adb_path,
                app_package=self.config.android.app_package,
            )
        return IOSDevice(
            bundle_id=self.config.ios.bundle_id,
            udid=self.config.ios.udid,
        )

    def _execute_action(self, platform: Platform, row: TrackingRow, *, manual: bool) -> datetime:
        device = self._get_device(platform)
        if manual:
            record = device.execute_manual_action(row.operation_path, row.operation_data)
            return record.triggered_at

        if platform == "android" and self.config.android.app_package:
            record = device.execute_appium_action(
                appium_server=self.config.android.appium_server,
                app_package=self.config.android.app_package,
                app_activity=self.config.android.app_activity,
            )
            return record.triggered_at

        if platform == "ios" and self.config.ios.bundle_id:
            record = device.execute_appium_action(
                appium_server=self.config.ios.appium_server,
                bundle_id=self.config.ios.bundle_id,
            )
            return record.triggered_at

        record = device.execute_manual_action(row.operation_path, row.operation_data)
        return record.triggered_at

    def verify_row(
        self,
        row: TrackingRow,
        *,
        platform: Platform,
        manual: bool = True,
        file_bug: bool = True,
        dry_run: bool = False,
        trigger_at: datetime | None = None,
    ) -> VerifyItemResult:
        if row.pending_list:
            return VerifyItemResult(
                tracking_id=row.tracking_id,
                event_name=row.event_name,
                passed=False,
                summary="跳过(待确认)",
                validation=ValidationResult(
                    passed=False,
                    status="skipped_pending",
                    expected_count=row.expected_count,
                    actual_count=0,
                ),
            )

        device = self._get_device(platform)
        try:
            device_info = device.get_device_info()
        except RuntimeError:
            device_info = None

        triggered_at = trigger_at or self._execute_action(platform, row, manual=manual)
        before = self.config.verification.time_window_before_sec
        after = self.config.verification.time_window_after_sec
        start_time = triggered_at - timedelta(seconds=before)
        end_time = triggered_at + timedelta(seconds=after)

        events = self.log_client.query_events(
            event_name=row.event_name,
            device_id=device_info.device_id if device_info else None,
            app_version=device_info.app_version if device_info else None,
            start_time=start_time,
            end_time=end_time,
        )

        expected_values = {
            "page_name": row.page_name,
            "block_name": row.block_name,
            "element_name": row.element_name,
            "event_name": row.event_name,
        }
        expected_values = {k: v for k, v in expected_values.items() if v and k in row.key_fields}

        validation = validate_tracking_event(
            events,
            event_name=row.event_name,
            expected_count=row.expected_count or self.config.verification.default_expected_count,
            key_fields=row.key_fields,
            expected_field_values=expected_values,
            start_ts=start_time.timestamp(),
            end_ts=end_time.timestamp(),
            device_id=device_info.device_id if device_info else None,
            app_version=device_info.app_version if device_info else None,
        )

        bug_id = ""
        if not validation.passed and file_bug and not dry_run:
            ticket = self.bug_filer.create_bug(row, validation, platform)
            bug_id = ticket.ticket_id

        return VerifyItemResult(
            tracking_id=row.tracking_id,
            event_name=row.event_name,
            passed=validation.passed,
            summary=validation.summary(),
            validation=validation,
            bug_id=bug_id,
        )

    def verify_workbook(
        self,
        workbook_path: str | Path,
        *,
        platform: Platform,
        tracking_ids: list[str] | None = None,
        manual: bool = True,
        file_bug: bool = True,
        dry_run: bool = False,
        write_back: bool = True,
        trigger_at: datetime | None = None,
    ) -> VerifyRunReport:
        workbook_path = Path(workbook_path)
        rows = read_workbook_rows(workbook_path)
        if tracking_ids:
            id_set = set(tracking_ids)
            rows = [r for r in rows if r.tracking_id in id_set]

        items: list[VerifyItemResult] = []
        passed = failed = skipped = 0

        for row in rows:
            item = self.verify_row(
                row,
                platform=platform,
                manual=manual,
                file_bug=file_bug,
                dry_run=dry_run,
                trigger_at=trigger_at,
            )
            items.append(item)

            if item.summary.startswith("跳过"):
                skipped += 1
            elif item.passed:
                passed += 1
            else:
                failed += 1

            if write_back and not dry_run:
                update_workbook_row(
                    workbook_path,
                    row.tracking_id,
                    platform=platform,
                    result=item.summary,
                    json_payload=item.validation.json_text,
                    bug_id=item.bug_id,
                )

        return VerifyRunReport(
            platform=platform,
            workbook_path=workbook_path,
            total=len(items),
            passed=passed,
            failed=failed,
            skipped=skipped,
            items=items,
        )
