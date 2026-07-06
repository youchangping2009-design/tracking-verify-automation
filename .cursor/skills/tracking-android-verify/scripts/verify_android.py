#!/usr/bin/env python3
"""Android 埋点真机验证。"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve()
for parent in ROOT.parents:
    if (parent / "tracking_common").exists():
        ROOT = parent
        break
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tracking_common.cli import verify_cmd  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Android 埋点真机验证")
    parser.add_argument("--workbook", required=True)
    parser.add_argument("--ids")
    parser.add_argument("--auto", action="store_true")
    parser.add_argument("--no-bug", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--config")
    args = parser.parse_args()

    argv = [
        "--workbook",
        args.workbook,
        "--platform",
        "android",
    ]
    if args.ids:
        argv.extend(["--ids", args.ids])
    if args.auto:
        argv.append("--auto")
    if args.no_bug:
        argv.append("--no-bug")
    if args.dry_run:
        argv.append("--dry-run")
    if args.config:
        argv.extend(["--config", args.config])
    return verify_cmd(argv)


if __name__ == "__main__":
    raise SystemExit(main())
