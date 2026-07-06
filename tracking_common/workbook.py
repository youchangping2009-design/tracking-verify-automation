from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.utils import get_column_letter


# 原始 CSV 常见列名映射
RAW_COLUMN_ALIASES: dict[str, list[str]] = {
    "tracking_id": ["埋点编号", "编号", "ID", "id"],
    "page_name": ["页面名称", "页面", "page", "page_name"],
    "block_name": ["区块名称", "区块", "block", "block_name"],
    "element_name": ["元素名称", "元素", "element", "element_name"],
    "event_name": ["事件名", "事件", "EID", "eid", "event", "event_name"],
    "description": ["重要描述", "描述", "说明", "description"],
    "requirement": ["版本开发需求记录", "需求记录", "需求", "requirement"],
}

# 整理版固定列顺序
WORKBOOK_COLUMNS: list[str] = [
    "埋点编号",
    "页面名称",
    "区块名称",
    "元素名称",
    "事件名",
    "重要描述",
    "操作路径",
    "操作数据",
    "定位/验证说明",
    "需求/APP依据",
    "预期事件数",
    "关键字段",
    "疑问点/待确认",
    "待确认清单",
    "安卓测试结果",
    "iOS测试结果",
    "黏贴json",
    "Bug单号",
    "版本开发需求记录",
]


def _cell_str(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    if text.lower() == "none":
        return ""
    return text


@dataclass
class TrackingRow:
    tracking_id: str
    page_name: str
    block_name: str
    element_name: str
    event_name: str
    description: str
    operation_path: str = ""
    operation_data: str = ""
    verify_note: str = ""
    requirement_basis: str = ""
    expected_count: int = 1
    key_fields: list[str] = field(default_factory=list)
    pending_question: str = ""
    pending_list: str = ""
    android_result: str = ""
    ios_result: str = ""
    json_payload: str = ""
    bug_id: str = ""
    requirement: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "埋点编号": self.tracking_id,
            "页面名称": self.page_name,
            "区块名称": self.block_name,
            "元素名称": self.element_name,
            "事件名": self.event_name,
            "重要描述": self.description,
            "操作路径": self.operation_path,
            "操作数据": self.operation_data,
            "定位/验证说明": self.verify_note,
            "需求/APP依据": self.requirement_basis,
            "预期事件数": self.expected_count,
            "关键字段": json.dumps(self.key_fields, ensure_ascii=False),
            "疑问点/待确认": self.pending_question,
            "待确认清单": self.pending_list,
            "安卓测试结果": self.android_result,
            "iOS测试结果": self.ios_result,
            "黏贴json": self.json_payload,
            "Bug单号": self.bug_id,
            "版本开发需求记录": self.requirement,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TrackingRow:
        key_fields_raw = data.get("关键字段", "[]")
        if isinstance(key_fields_raw, str):
            try:
                key_fields = json.loads(key_fields_raw) if key_fields_raw else []
            except json.JSONDecodeError:
                key_fields = [f.strip() for f in key_fields_raw.split(",") if f.strip()]
        else:
            key_fields = list(key_fields_raw or [])

        expected = data.get("预期事件数", 1)
        try:
            expected_count = int(expected)
        except (TypeError, ValueError):
            expected_count = 1

        return cls(
            tracking_id=_cell_str(data.get("埋点编号", "")),
            page_name=_cell_str(data.get("页面名称", "")),
            block_name=_cell_str(data.get("区块名称", "")),
            element_name=_cell_str(data.get("元素名称", "")),
            event_name=_cell_str(data.get("事件名", "")),
            description=_cell_str(data.get("重要描述", "")),
            operation_path=_cell_str(data.get("操作路径", "")),
            operation_data=_cell_str(data.get("操作数据", "")),
            verify_note=_cell_str(data.get("定位/验证说明", "")),
            requirement_basis=_cell_str(data.get("需求/APP依据", "")),
            expected_count=expected_count,
            key_fields=key_fields,
            pending_question=_cell_str(data.get("疑问点/待确认", "")),
            pending_list=_cell_str(data.get("待确认清单", "")),
            android_result=_cell_str(data.get("安卓测试结果", "")),
            ios_result=_cell_str(data.get("iOS测试结果", "")),
            json_payload=_cell_str(data.get("黏贴json", "")),
            bug_id=_cell_str(data.get("Bug单号", "")),
            requirement=_cell_str(data.get("版本开发需求记录", "")),
        )


def _normalize_header(name: str) -> str:
    return re.sub(r"\s+", "", str(name or "")).lower()


def _resolve_column(headers: list[str], aliases: list[str]) -> str | None:
    normalized = {_normalize_header(h): h for h in headers}
    for alias in aliases:
        key = _normalize_header(alias)
        if key in normalized:
            return normalized[key]
    return None


def _build_column_map(headers: list[str]) -> dict[str, str | None]:
    return {field: _resolve_column(headers, aliases) for field, aliases in RAW_COLUMN_ALIASES.items()}


def _infer_operation_path(page: str, block: str, element: str) -> str:
    parts = [p for p in [page, block, element] if p]
    if not parts:
        return "待补充：请明确页面入口与操作步骤"
    return " -> ".join(parts)


def _infer_operation_data(page: str, block: str, element: str, description: str) -> str:
    hints: list[str] = []
    text = f"{page}{block}{element}{description}".lower()
    if any(k in text for k in ["登录", "login"]):
        hints.append("准备已登录测试账号")
    if any(k in text for k in ["曝光", "浏览", "展示", "view", "expose"]):
        hints.append("进入页面后停留 3 秒等待曝光上报")
    if any(k in text for k in ["点击", "click", "tap"]):
        hints.append("确保目标元素可见后执行一次点击")
    if any(k in text for k in ["筛选", "filter"]):
        hints.append("准备可用筛选条件与测试数据")
    if not hints:
        hints.append("按操作路径进入目标页面/区块并完成一次触发动作")
    return "；".join(hints)


def _infer_verify_note(description: str, event_name: str) -> str:
    desc = description.lower()
    if any(k in desc for k in ["曝光", "expose", "view"]):
        return f"验证 {event_name or '目标事件'} 在曝光场景下上报 1 次，且页面/区块字段与当前上下文一致"
    if any(k in desc for k in ["点击", "click"]):
        return f"验证 {event_name or '目标事件'} 在点击后上报 1 次，点击一次不应重复上报"
    return f"验证 {event_name or '目标事件'} 按需求口径上报，字段与需求一致"


def _infer_key_fields(description: str, requirement: str) -> list[str]:
    text = f"{description} {requirement}"
    candidates = re.findall(r"[a-zA-Z_][a-zA-Z0-9_]*", text)
    common = ["page_name", "block_name", "element_name", "event_name", "from_nav", "content_type"]
    found = [c for c in candidates if c in common or "_" in c]
    if found:
        return sorted(set(found))
    return ["page_name", "event_name"]


def _detect_pending(row: TrackingRow) -> tuple[str, str]:
    pending_items: list[str] = []
    combined_text = f"{row.description} {row.requirement}"
    if not row.page_name:
        pending_items.append("缺少页面名称")
    if not row.event_name:
        pending_items.append("缺少事件名/EID")
    if not row.element_name and "点击" in combined_text:
        pending_items.append("点击类埋点缺少元素名称")
    if "待确认" in combined_text or "?" in combined_text or "？" in combined_text:
        pending_items.append("需求描述含待确认项，需产品/开发确认口径")
    if not pending_items:
        return "", ""
    joined = "；".join(pending_items)
    return joined, joined


def _next_tracking_id(index: int) -> str:
    return f"T{datetime.now():%Y%m%d}{index:03d}"


def enrich_row(raw: dict[str, str], index: int) -> TrackingRow:
    tracking_id = raw.get("tracking_id", "").strip() or _next_tracking_id(index)
    page = raw.get("page_name", "").strip()
    block = raw.get("block_name", "").strip()
    element = raw.get("element_name", "").strip()
    event = raw.get("event_name", "").strip()
    desc = raw.get("description", "").strip()
    requirement = raw.get("requirement", "").strip()

    row = TrackingRow(
        tracking_id=tracking_id,
        page_name=page,
        block_name=block,
        element_name=element,
        event_name=event,
        description=desc,
        operation_path=_infer_operation_path(page, block, element),
        operation_data=_infer_operation_data(page, block, element, desc),
        verify_note=_infer_verify_note(desc, event),
        requirement_basis=requirement or desc,
        expected_count=1,
        key_fields=_infer_key_fields(desc, requirement),
        requirement=requirement,
    )
    q, plist = _detect_pending(row)
    row.pending_question = q
    row.pending_list = plist
    return row


def read_csv_rows(csv_path: str | Path) -> list[TrackingRow]:
    csv_path = Path(csv_path)
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames or []
        col_map = _build_column_map(headers)
        rows: list[TrackingRow] = []
        for idx, record in enumerate(reader, start=1):
            raw = {
                key: str(record.get(col, "") or "").strip() if col else ""
                for key, col in col_map.items()
            }
            rows.append(enrich_row(raw, idx))
        return rows


def read_workbook_rows(xlsx_path: str | Path) -> list[TrackingRow]:
    wb = load_workbook(xlsx_path)
    ws = wb.active
    headers = [str(c.value or "").strip() for c in ws[1]]
    rows: list[TrackingRow] = []
    for row_idx in range(2, ws.max_row + 1):
        data = {
            headers[i]: ws.cell(row=row_idx, column=i + 1).value
            for i in range(len(headers))
            if headers[i]
        }
        if not any(str(v or "").strip() for v in data.values()):
            continue
        rows.append(TrackingRow.from_dict(data))
    return rows


def write_workbook(rows: list[TrackingRow], output_path: str | Path) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()
    ws = wb.active
    ws.title = "埋点测试执行表"

    for col_idx, header in enumerate(WORKBOOK_COLUMNS, start=1):
        ws.cell(row=1, column=col_idx, value=header)

    for row_idx, item in enumerate(rows, start=2):
        data = item.to_dict()
        for col_idx, header in enumerate(WORKBOOK_COLUMNS, start=1):
            value = data.get(header, "")
            ws.cell(row=row_idx, column=col_idx, value=value if value != "" else None)

    for col_idx, header in enumerate(WORKBOOK_COLUMNS, start=1):
        width = min(max(len(header) + 2, 12), 40)
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    wb.save(output_path)
    return output_path


def update_workbook_row(
    xlsx_path: str | Path,
    tracking_id: str,
    *,
    platform: str,
    result: str,
    json_payload: str = "",
    bug_id: str = "",
) -> None:
    wb = load_workbook(xlsx_path)
    ws = wb.active
    headers = [str(c.value or "").strip() for c in ws[1]]
    col_index = {h: i + 1 for i, h in enumerate(headers)}

    result_col = "安卓测试结果" if platform == "android" else "iOS测试结果"
    for row_idx in range(2, ws.max_row + 1):
        current_id = str(ws.cell(row=row_idx, column=col_index.get("埋点编号", 1)).value or "").strip()
        if current_id != tracking_id:
            continue
        if result_col in col_index:
            ws.cell(row=row_idx, column=col_index[result_col], value=result)
        if json_payload and "黏贴json" in col_index:
            ws.cell(row=row_idx, column=col_index["黏贴json"], value=json_payload)
        if bug_id and "Bug单号" in col_index:
            ws.cell(row=row_idx, column=col_index["Bug单号"], value=bug_id)
        break
    else:
        raise KeyError(f"未找到埋点编号: {tracking_id}")

    wb.save(xlsx_path)


def csv_to_tracking_workbook(input_csv: str | Path, output_xlsx: str | Path | None = None) -> Path:
    input_csv = Path(input_csv)
    if output_xlsx is None:
        output_xlsx = input_csv.with_name(f"{input_csv.stem}_执行表.xlsx")
    rows = read_csv_rows(input_csv)
    return write_workbook(rows, output_xlsx)
