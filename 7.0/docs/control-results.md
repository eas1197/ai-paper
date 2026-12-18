# 控制模块历史离线复测

复测保留旧 unittest 断言和生产门禁。测试在一次性新引擎副本中运行。本地 Git 原件来自 901ea4b、a178cef 的父提交和 3572453 的父提交。两个未进 Git 的占位 README 从旧本机副本按原锁定 SHA-256 核验，保存在 tests/history。恢复步骤不依赖旧项目路径。原件恢复时校验原锁定内容，包括原有 Windows 换行字节。

| 旧套件 | 首轮失败项及处理 |
|---|---|
| 00 V002 | init_refuses_overwrite_and_leaves_submission_skipped、three_mode_creates_three_drafts_and_enables_review 原先缺期刊 V002 清单。沿旧注册表恢复归档框架声明后，three_mode 通过。init 进一步暴露原测试要求资源全部未建设，该测试只在临时复制时排除已建设资源快照，原断言通过。v001_history_was_preserved 缺私人历史档案，仍失败。 |
| 00 V003 | init_refuses_overwrite_and_leaves_submission_skipped、three_mode_creates_three_drafts_and_enables_review、issue_optional_in_api_and_cli_and_keeps_legacy_run_store 原先缺数据 V003 清单，再暴露写作 V011 说明和校验入口。按 V003 注册表恢复后这三项通过。v001_history_was_preserved 仍需私人历史档案。 |
| 00 V004 / V005 | 各一条 v001_history_was_preserved。恢复其可公开的锁定文件后，仍缺私人历史档案。其它各九项通过。 |
| 00 V006 | 原七条测试均卡在 setUp 读取 D01_问题演化.json。用明确标记 TEST 的合成源、双问句、机会记录、解释、反诘、来源路径和哈希生成契约包；合成审核回件由原代码绑定输入哈希。原七项通过，覆盖审查输入、边际收益、恢复与重复调用、问题卡读取、候选资格与未审查正式入口、终选门禁、机会重试与重复检测。 |

四个 v001_history_was_preserved 测试在同一归档边界受阻。当前独立 Git 历史不提供可用的原锁定本地资产清单、来源登记、会议纪要文本和截图。当前副本只恢复公开规范文本和可验证的框架档案。合成契约只用于 V006 逻辑回归。

设置 PAPER_TEST_ARCHIVE 为本地归档根目录，可在隔离副本尝试补入以上四件。只有与原锁定 SHA-256 逐字节一致的文件才能进入临时副本，未设置时不访问本地档案。历史测试运行结束后由临时目录管理器清理。


## 22 项逐条结论

① 为旧测试契约滞后，② 为原件或历史测试材料缺失，④ 为旧工作树已缺的历史资源。本轮没有证据显示这 22 项中有 ③ 迁移路径错误、⑤ 科研功能退化或 ⑥ 其他独立技术故障。恢复历史清单后，V002 首项另暴露旧测试缺乏初始环境隔离。下表按主因统计。四项历史原件测试另见 archive-recheck.json，六项 G5 详见 g5-results.md。

| 序号 | 套件 | 原测试 | 主因 | 处置 | 结果 |
|---|---|---|---|---|---|
| 1 | 00v002 | test_init_refuses_overwrite_and_leaves_submission_skipped | ④ 历史版资源缺件 | 恢复期刊 V002 清单，隔离未建设资源的初始环境 | 通过 |
| 2 | 00v002 | test_three_mode_creates_three_drafts_and_enables_review | ④ 历史版资源缺件 | 恢复期刊 V002 清单 | 通过 |
| 3 | 00v002 | test_v001_history_was_preserved | ② 原件缺失 | 按原 SHA-256 校验 137 件，4 件须本机档案 | 独立报错，带档案通过 |
| 4 | 00v003 | test_init_refuses_overwrite_and_leaves_submission_skipped | ④ 历史版资源缺件 | 恢复数据 V003 清单及写作 V011 入口和说明 | 通过 |
| 5 | 00v003 | test_three_mode_creates_three_drafts_and_enables_review | ④ 历史版资源缺件 | 恢复数据 V003 清单及写作 V011 入口和说明 | 通过 |
| 6 | 00v003 | test_issue_optional_in_api_and_cli_and_keeps_legacy_run_store | ④ 历史版资源缺件 | 恢复数据 V003 清单及写作 V011 入口和说明 | 通过 |
| 7 | 00v003 | test_v001_history_was_preserved | ② 原件缺失 | 按原 SHA-256 校验 137 件，4 件须本机档案 | 独立报错，带档案通过 |
| 8 | 00v004 | test_v001_history_was_preserved | ② 原件缺失 | 按原 SHA-256 校验 137 件，4 件须本机档案 | 独立报错，带档案通过 |
| 9 | 00v005 | test_v001_history_was_preserved | ② 原件缺失 | 按原 SHA-256 校验 137 件，4 件须本机档案 | 独立报错，带档案通过 |
| 10 | 00v006 | test_real_review_and_bad_inputs | ② 缺 D01/D02 | 隔离 TEST 证据、问题链和审核输入，原程序校验 | 通过 |
| 11 | 00v006 | test_marginal_gain_flow | ② 缺 D01/D02 | 隔离 TEST 证据、问题链和审核输入，原程序校验 | 通过 |
| 12 | 00v006 | test_resume_checks_pending_and_duplicate_invocations | ② 缺 D01/D02 | 隔离 TEST 证据、问题链和审核输入，原程序校验 | 通过 |
| 13 | 00v006 | test_prepare_scope_and_existing_question_cards | ② 缺 D01/D02 | 隔离 TEST 证据、问题链和审核输入，原程序校验 | 通过 |
| 14 | 00v006 | test_ineligible_candidates_and_unreviewed_formal_entry | ② 缺 D01/D02 | 隔离 TEST 证据、问题链和审核输入，原程序校验 | 通过 |
| 15 | 00v006 | test_snapshot_identity_and_g5_rejection | ② 缺 D01/D02 | 隔离 TEST 证据、问题链和审核输入，原程序校验 | 通过 |
| 16 | 00v006 | test_question_can_return_to_new_leads_and_duplicate_is_rejected | ② 缺 D01/D02 | 隔离 TEST 证据、问题链和审核输入，原程序校验 | 通过 |
| 17 | 04v004 | `test_full_joint_g5_freeze_and_tamper_detection` | ① 旧 G5 夹具滞后 | 从 04v008 既有 TEST 条目移用意义审查、概念审查、现实与理论连接及引言政策依据。沿用 04v004 已有合成上下文及证据 ID，发问范例 ID 从当前计划锁定的题库读取。 | 通过 |
| 18 | 04v007 | `test_full_joint_g5_freeze_and_tamper_detection` | ① 旧 G5 夹具滞后 | 从 04v008 既有 TEST 条目补齐意义审查，含四维判断、结果用途及题库发问动作。 | 通过 |
| 19 | 04v008 | `test_full_joint_g5_freeze_and_tamper_detection` | ① 旧 G5 夹具滞后 | 复用 05v008 `test_question_workflow.py` 已有 TEST 分析设计，补齐证据要求、模型匹配依据和控制变量台账。 | 通过 |
| 20 | 06v002 | `test_prepare_analyze_approve_export_and_tamper` | ① 旧 G5 夹具滞后 | 沿用补齐后的 04v004 夹具，保留 06 原协议、数据、重现检查及导出路径。 | 通过 |
| 21 | 06v002 | `test_protocol_change_after_freeze_blocks_cases_and_model` | ① 旧 G5 夹具滞后 | 同一夹具恢复进入冻结后协议变动检查。 | 通过 |
| 22 | 06v002 | `test_changed_protocol_after_main_start_cannot_be_confirmatory` | ① 旧 G5 夹具滞后 | 同一夹具恢复进入主分析启动后的协议变动检查。 | 通过 |
