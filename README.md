# 埋点验收自动化

基于《埋点 skill 使用与自动化》思路实现的完整工程：**CSV 整理 → Android/iOS 真机验证 → 日志字段判定 → 结果回写 → 缺陷提单**。

## 架构

```
原始埋点 CSV
    ↓  tracking-workbook-prepare
可执行 XLSX 工作簿
    ↓  tracking-android-verify / tracking-ios-verify
结构化结果 + 完整 JSON + Bug 单号
    ↓
修复后按埋点编号复测
```

## 快速开始

```bash
cd /Users/ycp/tracking-verify-automation
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 1. 整理 CSV
python3 -m tracking_common.cli prepare \
  --input examples/sample_tracking.csv \
  --output examples/sample_tracking_执行表.xlsx

# 2. 复制并修改配置
cp config/config.example.yaml config/config.yaml

# 3. Android 验证（默认人工触发 + 本地 sample 日志）
python3 .cursor/skills/tracking-android-verify/scripts/verify_android.py \
  --workbook examples/sample_tracking_执行表.xlsx \
  --ids T001

# 4. 离线完整演示（无需真机）
python3 scripts/demo_offline.py
```

## 三个 Skill

| Skill | 路径 | 作用 |
|-------|------|------|
| tracking-workbook-prepare | `.cursor/skills/tracking-workbook-prepare/` | CSV → 可执行 XLSX |
| tracking-android-verify | `.cursor/skills/tracking-android-verify/` | Android 真机验证闭环 |
| tracking-ios-verify | `.cursor/skills/tracking-ios-verify/` | iOS 真机验证闭环 |

在 Cursor 中可直接说「用 tracking-workbook-prepare 整理埋点表」触发对应 Skill。

## 硬规则

1. 不是只看有无日志，必须校验**事件数量 + 关键字段**
2. **完整 JSON** 必须回写到 `黏贴json` 列
3. **点击一次上报两次** 判定为多报 Bug
4. **Bug 按埋点编号单独提**
5. 查询绑定 **EID + 设备 + 版本 + 时间窗**
6. **待确认项** 跳过验证

## 配置说明

`config/config.yaml`（从 `config.example.yaml` 复制）：

| 模块 | 说明 |
|------|------|
| `log_query.adapter` | `file`（本地 JSON）或 `http`（日志平台 API） |
| `bug_filer.adapter` | `mock`（本地模拟单号）或 `yunxiao`（云效） |
| `android.*` | ADB / Appium / app_package |
| `ios.*` | udid / bundle_id / Appium |
| `verification.*` | 时间窗秒数、默认预期事件数 |

## 目录结构

```
tracking-verify-automation/
├── tracking_common/          # 共享库
│   ├── workbook.py           # CSV/XLSX 读写与整理
│   ├── validator.py          # 字段级判定
│   ├── log_query.py          # 日志查询适配器
│   ├── bug_filer.py          # 缺陷提单适配器
│   ├── device_android.py     # Android 设备/Appium
│   ├── device_ios.py         # iOS 设备/Appium
│   ├── verify_runner.py      # 验证编排
│   └── cli.py                # 命令行入口
├── .cursor/skills/           # Cursor Agent Skills
├── config/                   # 配置文件
├── examples/                 # 示例 CSV / 日志
├── scripts/demo_offline.py   # 离线演示
└── tests/                    # 单元测试
```

## 测试

```bash
pip install pytest
pytest -q
```

## 接入生产环境

1. **日志平台**：实现/调整 `HttpLogQueryClient` 的 query 参数与响应解析
2. **云效提单**：填写 `bug_filer.yunxiao.*`，按组织 API 微调 `YunxiaoBugFiler`
3. **Appium 自动化**：配置 `app_package`/`bundle_id`，使用 `--auto` 模式
4. **复测**：修复后对相同 `--ids` 再次执行，对照 `黏贴json` 历史记录

## 工作簿固定列

埋点编号、页面名称、区块名称、元素名称、事件名、重要描述、操作路径、操作数据、定位/验证说明、需求/APP依据、预期事件数、关键字段、疑问点/待确认、待确认清单、安卓测试结果、iOS测试结果、黏贴json、Bug单号、版本开发需求记录
