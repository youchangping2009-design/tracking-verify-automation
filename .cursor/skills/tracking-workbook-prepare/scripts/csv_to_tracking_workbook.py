#!/usr/bin/env python3
"""原始埋点 CSV -> 可执行 XLSX 工作簿。"""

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

from tracking_common.workbook import csv_to_tracking_workbook  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="整理原始埋点 CSV 为可执行测试工作簿")
    parser.add_argument("--input", required=True, help="原始埋点 CSV 路径")
    parser.add_argument("--output", help="输出 XLSX 路径")
    args = parser.parse_args()

    output = csv_to_tracking_workbook(args.input, args.output)
    print(f"已生成: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
