---
name: tracking-android-verify
description: >-
  执行 Android 埋点真机验证：连接设备、按整理版工作簿触发场景、查询日志、
  字段级判定、回写测试结果与完整 JSON、未通过按埋点编号提 Bug。
  当用户提到 Android 埋点验证、tracking-android-verify、安卓埋点验收时使用。
---

# tracking-android-verify

## 硬规则（必须遵守）

1. **不是只看有无日志**：必须校验事件数量 + 关键字段
2. **完整 JSON 必须回写**到 `黏贴json` 列（通过/未通过都要写）
3. **点击一次上报两次 = Bug**（OVER_REPORT）
4. **Bug 必须按埋点编号单独提**，不能合并
5. **查询必须绑定**：EID + 设备 + 版本 + 时间窗
6. **待确认项跳过验证**，结果写「跳过(待确认)」

## 前置条件

- 已完成 `tracking-workbook-prepare` 生成的 XLSX
- `config/config.yaml` 已配置（可复制 `config.example.yaml`）
- Android 设备已连接（`adb devices` 可见）
- 日志平台 adapter 可用（默认 `file` 读本地 JSON；生产改 `http`）

## 执行命令

```bash
# 人工触发（默认）：脚本打印操作路径，测试手动点页面
python3 .cursor/skills/tracking-android-verify/scripts/verify_android.py \
  --workbook /绝对路径/埋点列表_执行表.xlsx

# 仅验证指定编号
python3 .cursor/skills/tracking-android-verify/scripts/verify_android.py \
  --workbook /绝对路径/埋点列表_执行表.xlsx \
  --ids T001,T002

# Appium 自动执行（需配置 app_package/app_activity 且 Appium 服务已启动）
python3 .cursor/skills/tracking-android-verify/scripts/verify_android.py \
  --workbook /绝对路径/埋点列表_执行表.xlsx \
  --auto

# 演练：不写回、不提 Bug
python3 .cursor/skills/tracking-android-verify/scripts/verify_android.py \
  --workbook /绝对路径/埋点列表_执行表.xlsx \
  --dry-run
```

## 验证四层

| 层级 | 检查 |
|------|------|
| 设备层 | 在线、版本、登录态 |
| 场景层 | 操作路径、测试数据、元素可见 |
| 日志层 | 事件上报、时间窗、本机本版本 |
| 判定层 | 多报/少报/错报/缺字段 |

## 回写规范

- `安卓测试结果`：通过 / 未通过(CODE) / 跳过(待确认)
- `黏贴json`：匹配到的完整事件 JSON 数组（indent=2）
- `Bug单号`：未通过且已提单时写入

## 缺陷描述模板

```
埋点编号: {tracking_id}
平台: android
页面路径: {operation_path}
事件名: {event_name}
验证说明: {verify_note}
问题明细: [NO_EVENT|UNDER_REPORT|OVER_REPORT|MISSING_FIELD|WRONG_FIELD]
完整 JSON: {json}
```

## 修复后复测

使用相同 `--ids` 与原工作簿再次执行，对照历史 `黏贴json` 差异。
