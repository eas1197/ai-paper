# AI Paper（社研经纬）更新说明（2026-12-02 ～ 2026-12-10）

> 对应 GitHub 仓库：`https://github.com/eas1197/ai-paper.git`（分支 `main`）  
> 版本定位：**AI Paper 6.0C · 写作质量与通用写作链改造版（学术写作原则 v3）**

---

## 一、近期完成了什么（整合 Codex 早期记录与本阶段改造）

### 1. 篇幅规划与 Token / 成本控制（2026-12-03 ～ 12-05，含 Codex 阶段）
- **新增篇幅控制模块** `07_三稿独立写作/v014_第14版/tools/length07.py`：确立正式论文 13,000–15,000 字（参考目标 14,000 字，通用区间 1,300–20,000 字）的定性/定量分章篇幅规划、返修前后字数对比与净正文统计。
- **新增调用计量与上下文精简模块**：`11_文献采集适配/v007_第7版/tools/call_usage.py`、`00_项目控制/v009_第9版/tools/writing_request_context.py`、`00_项目控制/v009_第9版/tools/local_plan_revision.py`，支持方案层局部修订、紧凑上下文投影与调用用量计量。
- **完善断点续跑与定性研究准备**：升级 `00_项目控制/v009_第9版/tools/resume_writing.py`、`staged_topic.py`、`topic_funnel.py`、`question_binding.py` 及 `06_数据方法与分析/v005_第5版/tools/framework.py`、`qual_materials.py`。

### 2. 写作提示词审计与物业治理 A/B 对照实验（2026-12-06 ～ 12-08）
- 在物业治理课题（`formal_selfgov_20261129`）第 2 章《文献综述与分析框架》上，以同一模型（`gpt-6.2-sol`, `web=False`）、同一份 V15 细纲与同一批 22 篇冻结文献做 A/B 对照实验。
- **定位根因**：旧生产入口（A 路径）丢失了 V15 细纲的 `answer_strategy`、`chapter_sequence`、`framework`、`review_paths`/`review_synthesis`、分节 `paragraphs`、显式章号 `heading` 及 `core_readings.claims` 页码定位，同时塞入大量爬虫哈希元数据；直接传原始细纲（B 路径）则因细纲中含 `D1–D4` 与内部编号导致正文泄漏。
- **确定改造原则**：保留完整细纲论证主线、章间关系、分节任务与页码，在请求构造阶段确定性清洗 `D1–D9` 与内部 ID，并将风格规则收束为两条共享原则。

### 3. 通用写作流程改造（定性 + 定量双线统一，2026-12-08 ～ 12-10）
- **升级学术写作原则至 v3**（`07_三稿独立写作/v014_第14版/templates/文字要求.md`）：
  1. 在材料支持范围内直接展开判断和论证，减少反复自我辩护，必要限定放在影响判断的位置；
  2. 用学术而自然的中文写作，普通文献以内容领句、出处随论述标注，经典理论介绍和必要理论对话可直接提作者；
  3. 摘要设为 300–450 字参考篇幅，正文不夹带括注与内部编号，由后台台账追溯证据，`关键词：` 以分号分隔 4–6 项。
- **定性全链路打通与加固**（`07_三稿独立写作/v014_第14版/tools/qualitative07.py`）：
  - `chapter_request()` v3 分支：向全部章节完整透传清洗后的 `answer_strategy`、`chapter_sequence`（含 `task` 与 `bridge`）、`framework`、精简 `source_catalog`、`core_readings`（含页码）、`chapter_only`（含显式编号 `heading` 与清洗后的 `development_tasks`）及 `chapter_length`；清洗经验章/结论章 `research_findings.explanation` 并注入 `matrix_status`（`tentative` vs `unresolved`），非经验章省略空 `research_findings`，移除 `language_texts` 避免旧语言手册覆盖 v3 原则。
  - `scoped_revision_request()` 与新增 `full_rewrite_request()`（`context_version="full_v1"`）：局部返修与整稿重写统一继承细纲主线、章间关系与 v3 风格，剥离冗余大表与旧语言手册（保留非 v3/legacy 向后兼容）。
  - `abstract_chapters_request()` 与 `receive()` 引注分轨：从已完成各章自动提炼摘要，摘要走后台矩阵追溯（不强制文内括注），正文严格校验引注；`DRAFT_SCHEMA.claim_type` 补齐枚举约束。
  - **跨章合稿与引注修复**：`prior_chapters` 补传著录 `entry`；`assemble_chapters()` / `merge_scoped_revision()` 允许同 `source_id` + 等价 `marker` 的著录标点微差合并并规范化比对 `marker` 外层括号；`model_instruction()` 强制不同 `source_id` 分配全篇唯一 `marker`，并明确仅 `tentative` 维度用 `claim_type='result'`、`unresolved` 维度用 `direct/synthesis`。
- **共享叙事引注与合并括注等价匹配**（`07_三稿独立写作/v014_第14版/tools/manuscript07.py`）：
  - 新增 `citation_marker_matches(marker, text)`，统一接入定量 `audit()` 与定性 `receive()`/`merge_scoped_revision()`，支持标准括注、合并多篇括注（如 `（许琪，2013；陶涛等，2022）`）、带页码括注（如 `（唐灿等，2009，第31页）`）及 `作者（年份）` 叙事引注（如 `Gouldner（1960）`、`Espeland和Sauder（2007）`），严格拒收换年份、换作者、缺年份/作者或页码不符的真实错引。
- **定量路线同步透传**（`07_三稿独立写作/v014_第14版/tools/paragraph07.py`、`stage07.py`）：
  - 引入 `SHARED_STYLE_PRINCIPLES`，`writing_task.json` 透传 `accepted_hypotheses` 与精简指令；`compile_plan()` 透传可选 `answer_strategy`、自动聚合 `section_sequence`（章间关系）、每段回填 `section_length`（篇幅目标）并保留 `source_material` 中的文献页码 `locator`。G3 历史快照文件零改动。

### 4. 回归测试与真实写作链验收
- **离线全量回归全部通过**：
  - `07_三稿独立写作/v014_第14版/tests`：**34 项（33 通过，1 跳过）**
  - `07_三稿独立写作/v015_第15版/tests`：**5 项通过**
  - `00_项目控制/v009_第9版/tests`：**57 项通过**
- **物业治理专项验证（2026-12-08）**：新版 V14 第 2 章综述（4,843 字，0 泄漏、章号与 4 分节 100% 命中）与摘要提炼（409 字，0 括注、0 内部编号、`receive()` 0 错误）均通过。
- **C02 固定基准全链贯通（2026-12-08 ～ 12-10）**：确立今后通用写作流程真实内容验收统一以 **C02** 为固定基准。新版 V14 已覆盖 C02 全 8 章（全章型）+ 第 5 章真实局部返修（`revision_delta` 严格仅改第 5 章，返修后第 5 章 `receive()` 0 错误）+ 完整 8 章自动提炼摘要（378 字，0 括注、0 内部编号、`receive()` 0 错误）；全篇净正文 13,663 字，8/8 章字数全部精准落在本章规划区间内，正文 0 `D1–D5`/内部 ID 泄漏。

### 5. 默认写作流程切换至 v016_第16版（原写作b.3，直连上游选题，2026-12-10）
- **新增规范与库文件**：根目录[语言库与结构库要求.md](语言库与结构库要求.md)，配套 `07_三稿独立写作/v016_第16版/libraries/structure_library.json`（v3）与 `language_library.json`（v2）。
- **直连上游选题冻结**：
  - `socioweave.py write` 与 `00_项目控制/v005_第5版/module_registry.json` 默认切换至 **`07_三稿独立写作/v016_第16版/tools/pipeline_b.py`**；原 `v014_第14版` 保留为 `socioweave.py write-legacy`。
  - `00_项目控制/v009_第9版/tools/staged_topic.py` 的 `s08` 冻结输出附带 `writing_handoff` 提示，并支持 `--start-writing` 一键启动 `v016` 写作准备；也可随时执行 `python socioweave.py write start <run_id> --mode formal` 以只读方式承接已冻结选题。
- **核心改进**：剥离后台审计字段、取消大模型文本审查（改用确定性程序底线校验）、文献综述 2–3 组独立设节、定性框架紧扣核心概念自然推演且与经验章一一对应、经验分析内部按事实还原与对照推演展开、彻底移除方法章“研究边界”及软免责话术、适度学术书面语与《中国社会科学》原生 Word 排版。

---

## 二、当前最新版本与核心路径

### 1. 仓库与分支信息
- **GitHub 远程**：`https://github.com/eas1197/ai-paper.git`
- **主分支**：`main`
- **当前版本**：**AI Paper 6.0C · 写作链 v3 更新版（2026-12-10）**

### 2. 仓库内各核心模块最新版本与路径（相对仓库根目录）
| 模块 | 当前版本 | 仓库内路径 | 说明 / 主入口 |
| --- | --- | --- | --- |
| 项目总控（6.0C 漏斗与续写） | **v009_第9版** | `00_项目控制/v009_第9版/` | `tools/topic_funnel.py`、`staged_topic.py`、`resume_writing.py`、`writing_request_context.py`、`local_plan_revision.py` |
| 项目注册表与基础配置 | v005_第5版 | `00_项目控制/v005_第5版/` | `module_registry.json`、`project_config.json` |
| 公共知识底座（01–03） | v003 / v005 / v005 | `01_投稿期刊库/v003_第3版/`、`02_文章结构学习/v005_第5版/`、`03_学术语言学习/v005_第5版/` | 一次性锁定快照（哈希不变） |
| 议题文献与研究问题（04–05） | v008 / v008 | `04_议题文献与现实/v008_第8版/`、`05_研究问题与假设/v008_第8版/` | 文献检索、筛选与假设冻结 |
| 数据方法与分析（06） | **v005_第5版**（定性）/ v004（定量） | `06_数据方法与分析/v005_第5版/` | `tools/framework.py`、`qual_materials.py` |
| 默认写作与排版（07 · **v016**） | **v016_第16版**（原写作b.3） | `07_三稿独立写作/v016_第16版/` | `tools/pipeline_b.py`（默认 `socioweave.py write` 入口，直连选题 `write start`）、`libraries/`、`语言库与结构库要求.md` |
| 旧版写作规划（07 · V15，兼容） | v015_第15版 | `07_三稿独立写作/v015_第15版/` | `tools/writing_plan.py`（`socioweave.py plan`） |
| 旧版独立写作（07 · V14，兼容） | v014_第14版 | `07_三稿独立写作/v014_第14版/` | `tools/stage07.py`（`socioweave.py write-legacy`） |
| 文献采集适配（11） | **v007_第7版** | `11_文献采集适配/v007_第7版/` | `tools/codex_literature.py`、`call_usage.py` |
| 运行与版本文档 | v6.0 | `docs/v6.0/`、`CHANGELOG_2026-12-10.md` | `docs/v6.0/README.md`、`docs/v6.0/workflow.md` |

### 3. 本地工作区与实验产物路径（不随 Git 提交）
- **本地项目工作区根目录**：`E:\文章\ai论文`
  - 交接与日志：`WRITING_QUALITY_WORKLOG.md`、`WRITING_QUALITY_HANDOFF.md`、`WRITING_PROMPT_AUDIT.md`
  - 保留现稿（只读未覆盖）：`C02学术写作专项修订稿.md`、`商品房小区物业转型与业主自治.md`
- **本地 Git 开发工作树（直接对接 GitHub `origin/main`）**：`E:\文章\ai论文\.codex-task-temp\6.0c-field-publish`
- **本地验证产物目录**（按 `.gitignore` 保留在本地）：
  - 物业治理 A/B 对照：`E:\文章\ai论文\.codex-task-temp\writing-prompt-audit\ab-literature-20261208`
  - 物业治理新版 Ch2 / 摘要：`v3-refactored-lit-20261208`、`abstract-v2-20261208`
  - C02 固定基准全 8 章 + 局部返修 + 摘要：`E:\文章\ai论文\.codex-task-temp\writing-prompt-audit\c02-pipeline-v3-20261208`
