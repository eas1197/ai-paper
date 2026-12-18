# 6.0C 功能继承清单

## 证据口径

源为本地正式开发工作树 `E:\文章\ai论文\.codex-task-temp\6.0c-topic-standards-restore`。位置以该树为根。以下以 CLI 分发、直接调用、动态注册表以及实际打开文件的代码为证据。右栏的验证属于迁移验收用例。本次源码审计未运行真实研究。表内旧路径均按原相对路径迁入 core/engine，评判文档除外。逐文件哈希见 protection.json，以下行为验收以文末及 TESTING.md 为准。运行目录及控制状态按项目隔离，并保留底层 CLI 所需的相对布局。

## 入口和生产功能

| 功能及分类 | 旧入口、调用链及资源 | 旧输入 → 输出 | 新位置、迁移和验收 |
|---|---|---|---|
| CLI，生产 | `socioweave.py:23-42,156`，进程分发 topic/qual/write/write-legacy/plan/validate，另有 incubate/demo/audit | CLI 参数 → 原命令 stdout、退出码及运行文件 | `core/engine/socioweave.py`，原样分发。遍历帮助和退出码，执行隔离 demo 与 validate |
| 现行选题，生产 | `00_项目控制/v009_第9版/tools/staged_topic.py:1328` → `topic_funnel.py:567` → `topic_selection.py:660` 或本地 register → `topic_selection.py:330`；`academic_question.py` 和 `event_protocol.py` 提供学科、疑问生成、来源和比较要求 | run ID、学科、theme 或自主探索、web/local → 取材、独立事件、现实疑问、核心学术问句、具体题目、比较、最终选择及交接 | 保留 V009 文件组和提示词。mock 全链路断言 web 3→1、local 2→1、独立终选、空胜者合法、场域/材料/问句相互可追溯 |
| 公开亲历材料，生产 | `topic_funnel.read_materials/inventory/resolve_event_references/candidate_packets`；来源凭证由 open_receipts 校验，网搜与候选判断分阶段；`event_protocol.py` 核对不同事件及事实类型 | 网页原始凭证和来源 ID → 条件、情境、行动、结果及比较 | 同路径保留。回归真实形状的合成凭证、转载去重、失效来源和原始 locator |
| 本地访谈及观察，生产 | `topic_funnel.py:608-634` → `local_case_source.py` → `topic_selection.read_background/discovery_request/select`；经验原文和背景检索分别入账，候选生成与独立选择基于材料包 | 文件/目录或现成索引、范围 → 段落来源、相同材料检查、独立事件与人际关系、候选包 | 同路径保留，源资料留在项目空间。文件格式与段落映射用原测试，校验本地模式允许联网政策、学术与背景资料，未支持格式应显式报告 |
| 选题初查与正式交接，生产 | `topic_selection.initial_literature` → M11 V007 `codex_literature.collect`，`open_formal_from_handoff` 校验已有初查来源收据、复制独立反诘凭证、冻结研究问句并设为补查。具体 quota 由 `staged_topic.FUNNEL_LITERATURE` 给出 | 已选题、research_handoff.json 与初查资料 → 正式候选目录及 lineage | 原路径保留，测试 3＋30、重复开单复用、缺少凭证拒收及前置材料 hash 漂移 |
| 正式及兼容文献流程，生产/兼容 | `staged_topic.prepare`、`search_policy.json`、`codex_literature`、`native_receiving`、`provider_receipts`、`abstract_acquisition.job_lock`；中英文分轨配置保留总量。社会学九刊为中国社会科学、社会学研究、社会、探索与争鸣、中国青年研究、经济研究、管理世界、ASR、AJS。普通 staged 配置正式 5＋35、开发 5＋5，与生产 funnel 新交接的 3＋30 并存 | 分轨份额、期刊、摘要或全文证据、理论原著定位、外部批次、checkpoint → 文献矩阵、论文及理论溯源、合并矩阵 | 保留原配置、模板和锁，按入口及 manifest 解析 quota；测试跨批次去重、资质、出版链接及理论定位、摘要和全文边界、预算、已验证批次复用 |
| 研究问题和独立审查，生产/兼容 | `staged_topic.prepare/route`、`academic_question.py`、`question_binding.py`、`sociology_review.md`，V008 `topic32.TASKS/check` 仍用于正式反诘。标准／轻量审查分开；历史 funnel 由保存的 profile 分路 | 经验比较、初查、独立反诘、研究设计 → 冻结问句、材料审查、修订或归档 | 保留同目录分路，测试修改原问题被拒、技术失败和材料待核恢复；新流程一次独立终选，旧历史按原状态恢复 |
| 定性材料与分析，生产 | `qual` → M06 V005 `qual_materials.py`，调用 M04 V012、控制 V007/V009、写作 V015；`method_paths.select_method/verify_material_review` 与 `qual_materials.record_review/verify_reused_preliminary` 绑定通过的材料；正文入口 ingest 读 attempt | 已选题、材料证据、访谈与观察、审核记录 → 合法来源包、分析 attempt 中的理论和原文材料 | 复用旧命令及交换文件，验证先有定位凭证、既有初步资料可复用、证据边界不升级为确定结论 |
| 定量研究与 Stata，独立入口 | `incubate` 及 V009 `method_paths.py` 提供方法选择，M06 V004 `tools/stage06.py:615` 独立支持 execute/discover/metadata/status/capabilities；`data_adapters.py:54,105` 用 pandas 读取 Stata 数据和缺失值；`common06.py` 依赖控制 V004 与 M04 V004；注册表锁定 M06 V002 方法库 | 冻结协议、数据、变量及模型配置 → 分析包、结果表、验证、导出 | 保留旧路径和需求依赖，以合成 DTA 验证元数据、缺失值、协议及回归结果。方法入口存在，前端已验证合成 DTA 元数据，尚未验证向 V16 的真实交接，定性入口不可代用 |
| 写作规划及细纲，生产 | `write start/ingest/outline-request/save-outline` → V016 `ingest.py`、`outline_b.py`；`outline_b.load_structure_library` 加载 V016 结构库，`_validate_logic_plan` 和 argument units 检查主问句、综述推进和共同评述、框架、经验章逻辑、结论回应；`plan` 另入 V015 | 上游冻结的 s08_topic、分析 attempt、目标篇幅 → 证据包、细纲请求和已冻结 JSON/Markdown | 保留 V016 入口、V015 独立规划及原库；测试多自然段论证单元、四章标题、历史段落结构和自定义篇幅 |
| 正文、引注及长度，生产 | `write draft-request/save-draft` → `draft_b.build_draft_request/check_manuscript/save_draft`；V016 language_library.json 与细纲共同进入实际请求；检查引注、资料位置、指令痕迹、字符数及章节长度 | 冻结细纲、语言库、正文/参考文献 JSON → Markdown、引文与检查报告 | 同目录保留，测试正式 16000–20000、默认目标 18000、比例及自定义、兼容旧正文阈值，不把细纲内容当作正文要求交付 |
| 全文统修，生产 | `pipeline_b.cmd_voice` → `voice_b.prepare/run_native/receive/accepted`；原生调用从控制 V009 导入 `topic_funnel`，请求与回件绑定，`differences` 比对关键数字、引注及文本骨架；兼容窗口由 receive 守门 | 已通过正文及统修请求 → 修订 Markdown、统修凭证、检查 | 保留请求/回件/原生调用，验证数字、引文与关键信息改动被拒，统修凭证失效后不能当作已完成 |
| 排版导出，生产及兼容 | `write typeset` → V016 `typeset_b.typeset_work_dir/inspect_china_social_sciences_docx`、`voice_b.export_source`，借 V014 工具导出；`write-legacy` → V014 stage07 | 原稿或有效统修稿 → 《中国社会科学》DOCX 与版式检查 | 同路径保留。解包 DOCX 验证页版和标题及稿源，测试原稿/修订稿的选择规则。其它体例以各自原有接口为准 |
| 提供方、预算与消耗，生产/选配 | `topic_funnel.invoke_stage/completed_actor` → M11 V007 `codex_literature.cli_executable/cli_environment` 与 `call_usage.meter/enforce`；外部 `receive_external` + provider_receipts；V014 原有文件交付接口，M04 历史 providers.py 仍按各自配置 | Codex 本机 CLI 会话、外部批次和调用履历 → 原始结果、凭证、实测计量及缓存统计 | 后端调用同入口，不把 API key 作为 Codex CLI 前提。用合成计量日志验证预算、缓存计数、零数据和外部收据 |
| 暂停、恢复及复用，生产 | `staged_topic.prepare` 验证研究包 hash、按 checkpoint 补足分轨；`topic_funnel.completed_actor` 复用已完成回件；V016 `pipeline_b.inspect_status` 与 `voice_b.accepted` 根据文件及凭证推断状态 | 不完整项目运行目录、历史审查/来源收据与哈希 → 下一动作、可复用资料或错误 | 同项目副本续跑，既有结果不可删除；测试中断、重启、仅补缺、变更后旧下游回件失效。CLI 进程取消由产品层负责 |
| 期刊库、结构与语言资产，生产/兼容 | 期刊库 M01 V003 `tools/journals.py`；V016 生产写作加载 `libraries/structure_library.json` 与 `libraries/language_library.json`；控制注册表另外声明 M02 V005 与 M03 V005，供框架校验和旧链路 | 目标刊规则、已验收资源及文献证据 → 期刊配置/生产写作提示 | 保留独立资源与旧路径，验证真实请求包含关键条款，确认未经验证的历史资源不会替代现行资源 |
| 多稿评审及投稿适配，可选历史能力 | 控制 V005 注册表 M08 V002 以 three_plus_review 启用，M09 V003 `tools/submission.py` 带条件依赖；V014 `stage07.py` 有对应旧写作交付 | 多稿/研究稿件族、期刊库 → 筛选、候选适配队列 | 同路径保留可选 CLI 能力。回归选配及禁用状态、历史交付读取；本轮只离线 |
| 模拟与研发路径，实验/兼容 | `socioweave.py demo/audit`、V009 `research_experiment.py` 的 A/B arm、`staged_topic` dev 开关以及按保存 profile 的旧 funnel | 合成上下文或明确实验配置 → 实验结果及测试状态 | 单列离线入口和 fixtures，不能把模拟结果显示为研究完成 |
| 新评判，规划资料 | `13_评判/` 与 `研究构想/` 当前为源树未跟踪资料；注册表可选 08 是既有多稿筛选，作用另列 | 规划文档 → 产品说明 | 文档保留，界面仅预留，暂无评判算法迁移可验收 |

## 动态依赖保护

- `staged_topic.py:12-18` 首先挂载控制 V007/V008、M04 V012、M06 V005，再执行 `native_library.registry()`。`native_library.py:16-32` 读取控制 V006 原生检索候选注册表，再沿 previous_registry → phase2_registry → base_registry → production_registry 逐层打开 JSON，最后把生产 M04/M11、各候选的 M11、identity_module、现行 M11 插入 sys.path。路径以及插入顺序均有意义。仅迁源码而丢链式注册表或换同名模块会改变实际行为。
- M11 V007 `tools/{codex_literature,provider_receipts,call_usage}.py` 是现行适配。M04 V012 持有 `native_receiving.py` 及 `templates/native_response.schema.json`。控制 V009 读取 `search_policy.json` 和 `sociology_review.md`，归档时维护根级潜在研究选题库。V009 的 runs_candidate/runs_funnel 与 V016 默认写作运行目录存在相对位置约定。
- V016 `ingest.py:20-60` 根据运行 ID 或路径找 V009 源成果；`typeset_b.py:12` 跨到 V014；`voice_b.py:125` 跨到控制 V009；定性入口跨 V015；控制 validate 发现及验证旧版资源路径。按完整相对结构迁移，后续平移或重命名需基于两端同输入测试决定。
- 研究运行数据与临时文件包括旧 runs、来源原文、个人访谈、登录凭证和模型响应，使用新项目的私有独立工作空间。版本不明的旧实现或示例进入待确认清单，继续留在原树；本次静态审计无充分依据把具体旧目录判为可删除或明确废弃。
- 最低回归矩阵为控制 V009 的选题、学科、事件、定性材料、提供方及 method_paths 测试，M04 V012 原生注册表测试，M06 V004 定量测试、V005 外部材料测试，V016 的 test_logic_plan/test_voice_edit/test_writing_b，V014 的 author citations 与 external file tests，V015 的 test_writing_plan，以及从新根启动的 CLI demo、validate 和后端合成项目检查。通过条件以各回归原断言为准。

## 2026-12-18 当前离线回归

独立完整回归 363 项，358 通过，4 项因私人原件缺失报错，1 项按原规则跳过。原 22 项中 18 项在独立环境通过，另 4 项使用本机哈希匹配的原件定向复测通过。控制 V006 使用隔离 TEST 契约，不替代真实科研记录。未变更科研逻辑。 详见 control-results.md。旧引擎只有四个测试文件的夹具发生变化，1194 项原始哈希是迁移时基线。外部智能体接管及 API 接口边界见 ARCHITECTURE.md。

## 上轮隔离回归和兼容缺口

- 新引擎已补齐原注册表声明的目录、TRACE 状态入口、五刊提问资源、旧结构快照四项内容及其原哈希，以及两版定量代码都依赖的 M04 V004 工具。
- 首轮原断言通过 V009 选题等 64 项、M04 V012 原生资源 3 项、M06 V005 定性 4 项、V016 写作及统修 16 项和 V015 篇幅规划 5 项。V014 兼容写作运行 34 项，其中 1 项原测试跳过。详见 regression.json 与各套件日志。
- 控制 V002–V005 历史测试存在原树缺件，包括 V001 变更日志、M01 V002 和 M06 V003 清单。V004/V005 框架在补齐路径及结构库后各只剩 V001 变更日志错误。V006 选题历史测试要求原树未提供的 D01_问题演化.json，禁止拿其它研究成果代替。
- M01 V003 期刊调查快照包含旧树当前缺失的历史 SQLite 和 sources 证据文件。独立期刊工具原有合成测试通过。既有期刊快照完整复用仍须提供原锁定证据。
- M04 V007 旧测试的完整 G5 合成夹具有一项断言预期只报 quality_review 未绑定。补齐五刊提问资源后，生产检验另外报告 26 项选题意义审查字段无值，断言原样保留。实际科研、真实模型调用以及前端各阶段启动验收须另记。
- M04 V004/V007/V008 复测分别运行 22/28/28 项，各剩同名历史 G5 夹具失败。V004 现行检验报告 43 项，V007 报告 27 项，V008 报告 7 项，原断言均期望 1 项。V008 的额外项目包括分析证据和模型说明，以及控制变量的分析单位与同类定量全文依据。M05 V006 复测通过 19 项。
- 统计依赖安装后，M06 V004 定量套件通过 19 项。M06 V002 执行 17 项，3 项受 M04 V004 的历史 G5 夹具影响，其余 14 项通过。原有 DTA 标签及 Stata 扩展缺失值、回归计算、合并键和样本复核断言均原样执行。
- 清单内标为 engine 的 1194 个源文件与在新目录的迁移副本逐文件核对了 SHA-256，全部匹配。目录占位文件由新项目添加。

- 全量复测执行 21 套原测试，共 363 项，340 项通过、22 项失败或错误、1 项按原测试规则跳过。12 套通过，9 套存在上述兼容缺口。仅含目录占位的历史 V011 没有待执行测试文件，未计入 21 套。
- TRACE V005 清单的六份非运行证据已按原哈希复制。R06/R07/R08 共用的历史运行门禁文件只保留独立历史证据位置，由基线审计核验。

## 交付对照

- 本地和联网入口、事件来源、独立筛选、初查、正式接续、调用预算与恢复对应 00v009 的 64 项和 04v012 的 3 项。仅离线覆盖。页面从 eligible_candidates、winner 和文献矩阵读取已有结果。原漏斗不接受联网 theme，产品仅在本地入口提供该参数。
- 现行定量对应 06v004，定性对应 06v005。Web 数据清单与 Stata 元数据还通过 test_http 的隔离项目。独立定量主分析由根 CLI 的 quant 转发，未改成定性分析。
- 07v016 的 16 项覆盖论证、写作、统修、保真与排版。原版正常入口由 demo 再执行。浏览器导出已下载 DOCX 并核文件头，未进行真实论文版面验收。写作历史兼容对应 07v014、07v015，V014 一项因缺少上一轮实物而跳过。
- 规划文档 15 份。历史源码与运行资料去向逐项列入 inventory.json。历史夹具仅用于可选对照，见 archive-regression.json。未获确认的旧实现留在原树与本地 Git 历史，不作为已废弃功能处理。
