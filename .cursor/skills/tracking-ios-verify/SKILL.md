---
name: tracking-ios-verify
description: >-
  执行 iOS 埋点真机验证：连接设备、按整理版工作簿触发场景、查询日志、
  字段级判定、回写测试结果与完整 JSON、未通过按埋点编号提 Bug。
  当用户提到 iOS 埋点验证、tracking-ios-verify、苹果埋点验收时使用。
---

# tracking-ios-verify

## 硬规则（必须遵守）

与 Android Skill 完全一致：

1. 字段级判定，不是只看有无日志
2. 完整 JSON 必须回写
3. 点击一次上报两次 = Bug
4. Bug 按埋点编号单独提
5. 查询绑定 EID + 设备 + 版本 + 时间窗
6. 待确认项跳过

## 前置条件

- 已完成 `tracking-workbook-prepare` 生成的 XLSX
- `config/config.yaml` 已配置
- iOS 真机已连接（或配置 `ios.udid`）
- 日志 adapter 可用

## 执行命令

```bash
python3 .cursor/skills/tracking-ios-verify/scripts/verify_ios.py \
  --workbook /绝对路径/埋点列表_执行表.xlsx

python3 .cursor/skills/tracking-ios-verify/scripts/verify_ios.py \
  --workbook /绝对路径/埋点列表_执行表.xlsx \
  --ids T003

python3 .cursor/skills/tracking-ios-verify/scripts/verify_ios.py \
  --workbook /绝对路径/埋点列表_执行表.xlsx \
  --auto

python3 .cursor/skills/tracking-ios-verify/scripts/verify_ios.py \
  --workbook /绝对路径/埋点列表_执行表.xlsx \
  --dry-run
```

## 平台差异

- 设备发现：`xcrun xctrace list devices` 或 `idevice_id -l`
- Appium：XCUITest + `bundle_id`
- 公共规则与 Android 保持一致，结果写入 `iOS测试结果` 列

## 回写与 Bug

- 结果列：`iOS测试结果`
- JSON 列：`黏贴json`（与 Android 共用，复测时注意平台）
- Bug 标题前缀：`[ios]`

## 修复后复测

```bash
python3 .cursor/skills/tracking-ios-verify/scripts/verify_ios.py \
  --workbook /绝对路径/埋点列表_执行表.xlsx \
  --ids T003
```
