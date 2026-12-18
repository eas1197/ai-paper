# 历史 G5 用例定向复测

工作树 E:\文章\AI-Paper-7.0。先逐项复现，再对同一批用例运行 `python -m unittest -v`，通过各版本独立的测试目录导入。结果为 6 项通过，无跳过。原总量统计仍以其对应运行记录为准。

| 套件 | 原断言所在测试 | 修复前 | 夹具处置 | 定向复测 |
|---|---|---|---|---|
| 04v004 | `test_full_joint_g5_freeze_and_tamper_detection` | G5 首轮错误数 43，原断言预期 1 | 从 04v008 既有 TEST 条目移用意义审查、概念审查、现实与理论连接及引言政策依据。沿用 04v004 已有合成上下文及证据 ID，发问范例 ID 从当前计划锁定的题库读取。 | 通过 |
| 04v007 | `test_full_joint_g5_freeze_and_tamper_detection` | G5 首轮错误数 27，预期 1 | 从 04v008 既有 TEST 条目补齐意义审查，含四维判断、结果用途及题库发问动作。 | 通过 |
| 04v008 | `test_full_joint_g5_freeze_and_tamper_detection` | G5 首轮错误数 7，预期 1 | 复用 05v008 `test_question_workflow.py` 已有 TEST 分析设计，补齐证据要求、模型匹配依据和控制变量台账。 | 通过 |
| 06v002 | `test_prepare_analyze_approve_export_and_tamper` | 复用 04v004 夹具，G5 首轮错误数 43，预期 1 | 沿用补齐后的 04v004 夹具，保留 06 原协议、数据、重现检查及导出路径。 | 通过 |
| 06v002 | `test_protocol_change_after_freeze_blocks_cases_and_model` | 复用 04v004 夹具，G5 首轮错误数 43，预期 1 | 同一夹具恢复进入冻结后协议变动检查。 | 通过 |
| 06v002 | `test_changed_protocol_after_main_start_cannot_be_confirmatory` | 复用 04v004 夹具，G5 首轮错误数 43，预期 1 | 同一夹具恢复进入主分析启动后的协议变动检查。 | 通过 |

本次修改位于三个 04 套件各自的 `tests/test_workflow.py` 中，仅涉及 `fixture05`。原断言、生产门禁及 06 测试源码保持原样。复测沿用既有 TEST 合成数据与输入字段，覆盖程序契约，不构成科研成果验收。
