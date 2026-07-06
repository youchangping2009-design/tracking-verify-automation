---
name: tracking-workbook-prepare
description: >-
  将原始埋点 CSV 整理为可直接执行测试的 XLSX 工作簿，自动补充操作路径、操作数据、
  验证说明、关键字段与待确认清单。当用户提到埋点表整理、CSV 转 Excel、
  tracking-workbook-prepare、埋点验收前置准备时使用。
---

# tracking-workbook-prepare

## 目标

把「不能直接测」的原始埋点 CSV，整理成 Android/iOS 验证 Skill 可稳定消费的执行表。

## 输入

- 原始埋点 CSV（至少包含：页面名称、区块名称、元素名称、事件名、重要描述）

## 输出

整理版 XLSX，固定包含以下列：

| 列名 | 说明 |
|------|------|
| 埋点编号 | 无则自动生成 `T{日期}{序号}` |
| 操作路径 | 页面 -> 区块 -> 元素 |
| 操作数据 | 测试账号/停留/点击等提示 |
| 定位/验证说明 | 曝光/点击/浏览判定口径 |
| 需求/APP依据 | 来自版本开发需求记录 |
| 预期事件数 | 默认 1 |
| 关键字段 | JSON 数组，如 `["page_name","from_nav"]` |
| 疑问点/待确认 | 缺失字段或需求不确定项 |
| 待确认清单 | 同上，供过滤跳过 |
| 安卓测试结果 / iOS测试结果 / 黏贴json / Bug单号 | 留空，供验证 Skill 回写 |

## 执行命令

```bash
python3 .cursor/skills/tracking-workbook-prepare/scripts/csv_to_tracking_workbook.py \
  --input /绝对路径/埋点列表.csv \
  --output /绝对路径/埋点列表_执行表.xlsx
```

或使用 CLI：

```bash
python3 -m tracking_common.cli prepare --input examples/sample_tracking.csv
```

## 规则

1. 若原始表缺少埋点编号，自动生成，不覆盖已有编号
2. 点击类埋点缺元素名称时，写入待确认清单
3. 需求描述含「待确认」字样时，标记为待确认，后续验证 Skill 应跳过
4. 输出表是后续 Skill 的**唯一执行入口**，不要手工改列名

## 完成后

告知用户输出路径，并提示下一步：

- Android：`tracking-android-verify`
- iOS：`tracking-ios-verify`
