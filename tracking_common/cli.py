from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from tracking_common.verify_runner import TrackingVerifier
from tracking_common.workbook import csv_to_tracking_workbook


def _print_report(report) -> None:
    print(f"\n平台: {report.platform}")
    print(f"工作簿: {report.workbook_path}")
    print(f"总计: {report.total} | 通过: {report.passed} | 未通过: {report.failed} | 跳过: {report.skipped}")
    for item in report.items:
        mark = "✓" if item.passed else "✗"
        bug = f" | Bug: {item.bug_id}" if item.bug_id else ""
        print(f"  {mark} [{item.tracking_id}] {item.event_name}: {item.summary}{bug}")


def prepare_cmd(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="原始埋点 CSV 整理为可执行 XLSX")
    parser.add_argument("--input", required=True, help="原始埋点 CSV 绝对/相对路径")
    parser.add_argument("--output", help="输出 XLSX 路径，默认与 CSV 同目录")
    args = parser.parse_args(argv)

    output = csv_to_tracking_workbook(args.input, args.output)
    print(f"已生成整理版工作簿: {output}")
    return 0


def verify_cmd(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Android/iOS 埋点真机验证")
    parser.add_argument("--workbook", required=True, help="整理版 XLSX 路径")
    parser.add_argument("--platform", choices=["android", "ios"], required=True)
    parser.add_argument("--ids", help="仅验证指定埋点编号，逗号分隔")
    parser.add_argument("--manual", action="store_true", default=True, help="人工触发动作（默认）")
    parser.add_argument("--auto", action="store_true", help="尝试 Appium 自动执行")
    parser.add_argument("--no-bug", action="store_true", help="未通过时不提 Bug")
    parser.add_argument("--dry-run", action="store_true", help="不写回表格、不提 Bug")
    parser.add_argument("--config", help="配置文件路径")
    args = parser.parse_args(argv)

    from tracking_common.config import load_config

    config = load_config(args.config) if args.config else load_config()
    verifier = TrackingVerifier(config)
    tracking_ids = [x.strip() for x in args.ids.split(",")] if args.ids else None

    report = verifier.verify_workbook(
        args.workbook,
        platform=args.platform,
        tracking_ids=tracking_ids,
        manual=not args.auto,
        file_bug=not args.no_bug,
        dry_run=args.dry_run,
        write_back=not args.dry_run,
    )
    _print_report(report)
    return 0 if report.failed == 0 else 1


def main() -> int:
    if len(sys.argv) < 2:
        print("用法: python -m tracking_common.cli <prepare|verify> ...")
        return 1
    command = sys.argv[1]
    rest = sys.argv[2:]
    if command == "prepare":
        return prepare_cmd(rest)
    if command == "verify":
        return verify_cmd(rest)
    print(f"未知命令: {command}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
