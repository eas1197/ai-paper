# v6.0 研究与写作交接

基线为 GitHub `main` 的 `7040488b885b7aed76ffbfb42ab2421f826ecf92`。交付分支为 `dev/v6.0-research-writing`，实现提交由本文件所在提交定位，可运行 `git log -1 -- docs/v6.0/RESEARCH_WRITING_HANDOFF.md`。开发在独立克隆完成。

## 附件任务续作

以 `bf55943` 接续开发。当前分支支持正式 6.0C 入口、理论采集前审查和分章写作。详细实现与离线验收边界见 [续作工作日志](RESEARCH_WRITING_WORKLOG.md)。下文 A 路线仍可用，新增的正式 B 路线如下。

```powershell
python socioweave.py topic init REAL_ID --mode formal --research-route B --review-policy light --theme "研究议题"
python socioweave.py topic prepare REAL_ID --mode formal
python socioweave.py topic research REAL_ID --mode formal --report research_packet.json
```

后续按阶段分轨交入真实快照。正式 B/light 的初查后依次进行学术初审和设计审查，再补查与终审。终审回答轻审三问，并满足标准社会学评审、学术价值和可行性条件。国际或跨国题可在初始化加 `--literature-allocation allocation.json`，文件形如 `{"reason":"场域及学术理由","initial":{"zh":2,"en":3},"supplemental":{"zh":17,"en":18}}`。默认国内配额保持不变。

初步可行性材料可以按原流程取得。正式定向采集在 `--conversion conversion.json --framework framework.json` 基础上加 `--theory-review REVIEW_DIR`。框架使用 `core_readings`、`review_paths`、`review_synthesis`，维度除旧字段外需 `theory_source_ids`、`conditions`、`intermediate_reasoning`、`observable`、`counterevidence`。阅读记录中的关键正文判断应使用 `claims` 记录 `claim`、`kind`、`locator`、`requires_fulltext`、`reading`。独立审查凭证采用原外部提供方收据，角色为 `theory_review`。请求 JSON 采用 `question_binding.theory_review_request` 的契约，包含完整 `framework`、`literature`、`theories` 及两份来源的哈希，响应至少有 `decision` 和 `reason`。请在成熟判断后提交 `pass`，保留原请求、响应及文件哈希。

`resume_writing.py` 生成 `progressive_v2` 方案，独审请求包含完整方案 JSON 与其哈希、文献记录、经验矩阵与渲染稿。V14 初稿默认逐章调用并合成，随后执行全文门禁和独立审查。独立审查须看分章上下文、并列尺度、段落论证及证据分配。真实失败须停在对应阶段，保留已形成的调用与失效原因。

## 需求与完成状态

| 需求 | 当前状态 | 实现和验收证据 |
| --- | --- | --- |
| RW-01 分轨检索 | 已实现，离线通过 | 中文七刊、ASR/AJS 按批次分轨。初查 3+2，正式补查 22+13，实验补查 3+2。使用既有身份、相关性和真实来源核验。跨阶段去重后分别检查缺额。 |
| RW-02 文献理解和理论建构 | 已实现 V15 输入与准备指令，待业务验收 | 核心文献七字段、解释路径、统一评述和理论推演。V15 绑定文献 ID 和分析矩阵。理论推演逻辑、文献理解深度由独立审查判断。 |
| RW-03 递进写作和复核 | 已实现，定向回归通过 | 分析后组织章节。逐章逐节明确问题、前置认识、论证和依据及承接。V14 按已审计划验证结构和主张证据，独立复核检查视角递进、章节衔接及理论与材料对应。 |
| RW-04 正式候选交接 | 已修复定性入口，端到端待验收 | 原示例的正式 B/轻审配置会被拒绝，正式候选也缺下游运行清单。正式 B/轻审为本次验收路线，正式 A/标准审查是备选。离线确认正式初始化、40 条来源快照夹具、下游契约回归。定量沿用原 06/07 注册表与统计证据门禁，无正式候选自动晋级。 |

## 修改文件

- `00_项目控制/v007_第7版/tools/run_mode.py` 验证正式候选清单与路径，保留实验入口。
- `00_项目控制/v009_第9版/tools/staged_topic.py` 创建正式候选清单，设定分轨配额，输出下一批和缺额，冻结采集回执哈希。
- `00_项目控制/v009_第9版/tools/resume_writing.py` 接收正式候选路径，在矩阵之后安排递进计划及独立审查。
- `11_文献采集适配/v007_第7版/tools/codex_literature.py` 按轨发起或接收批次，在合并去重后算净增和缺额，外部快照按该批刊物重新核验，识别基线历史检查点。
- `06_数据方法与分析/v005_第5版/tools/qual_materials.py` 为正式候选复用材料、矩阵和复核接口。
- `07_三稿独立写作/v015_第15版/tools/writing_plan.py` 校验文献与路径、证据对应和章节目，渲染并记录当前计划及矩阵哈希。
- `07_三稿独立写作/v014_第14版/tools/` 下 `s08_inputs07.py` 接收正式候选及经审计划，`manuscript07.py` 校验计划定义的章节，`qualitative07.py` 核对经验章节、摘要和结论的证据，增强独立审查指令并保留交付范围。
- v009 的 `test_research_route_b.py` 与 V15 的 `test_writing_plan.py` 新增离线来源夹具和递进路径回归，原单刊夹具继续覆盖历史合同。

## 离线结果

从仓库根目录执行。目录名对应本仓库版本。

```powershell
python -m unittest discover -s '00_项目控制/v009_第9版/tests'
python -m unittest discover -s '07_三稿独立写作/v015_第15版/tests'
python -m unittest discover -s '07_三稿独立写作/v014_第14版/tests' -p test_qualitative07.py
python -m unittest discover -s '07_三稿独立写作/v014_第14版/tests' -p test_s08_intake.py
python -m unittest discover -s '07_三稿独立写作/v014_第14版/tests' -p test_stage07.py
```

实际结果依次为 40 项通过、3 项通过、6 项通过、2 项通过、5 项通过且 1 项跳过。正式候选 `topic init`、`topic prepare` 和 `qual/plan --help` 离线冒烟成功。正式夹具从初查到补查产生 40 条经过快照验证链的合成记录，在中文补查达标后仍明确记录 13 条英文缺额；该测试通过设置夹具状态模拟初审交接。本段为早期离线验证记录。当前真实运行的恢复点见下文。

## Gemini 真实验收

1. 使用本分支的新运行 ID，并按上文命令启动正式 B/light。后续 topic 命令均带 `--mode formal`。依状态完成现实观察、独立反诘与议题定位。A 路线为备选，初始化时省略 `--research-route B --review-policy light`。
2. 初查和补查分别运行 `topic initial REAL_ID --mode formal --external-batch ZH.json` 或 `topic supplemental REAL_ID --mode formal --external-batch ZH.json`。同阶段第二批起加 `--resume`，每次用 `prepare` 读取 `next_track`。Gemini 取得真实可打开摘要，记录刊物、查询、展开的摘要、实际页面定位、快照及 SHA-256。英文优先出版商页面。经典理论单列。核查两阶段 `language_tracks.json`、采集回执和 `merged_literature.json`。用于理论关系的强结论应查原文相关段落。
3. 初审、设计审查、终审按 `prepare` 输出准备独立报告，用 `topic review REAL_ID --mode formal --report REVIEW.json` 登记。正式 B/light 的每份报告附 `provider_receipt`，含相对 RUN 的 `path` 和凭证文件的 `sha256`。凭证目录内 `request.json` 完整保存当前阶段 `prepare` 输出，`response.json` 保存独立调用返回的报告正文，角色为 `topic_review`。经审查进入 `s08_ready` 后执行 `topic s08 REAL_ID --mode formal`。正式候选保持 `formal_eligible: false`。选定性时应在研究设计审查前按接口取得初步材料和凭证。
4. `RUN` 指 `00_项目控制/v009_第9版/runs_candidate/REAL_ID`。先运行 `python socioweave.py qual --run RUN --attempt attempt_001 --conversion conversion.json`，再在相应场域用同一转换和 `--framework framework.json` 进行理论框架导向采集。用 `qual --run RUN --attempt attempt_001 --matrix findings.json` 录入真实分析和反例。定向采集必须同时指定上文所述 `--theory-review REVIEW_DIR`。正式矩阵独立审查由下一步自动发起。
5. 运行 `python 00_项目控制/v009_第9版/tools/resume_writing.py REAL_ID --mode formal --attempt attempt_001` 触发分析复核和 V15 规划。也可用 `python socioweave.py plan --run RUN --input plan_input.json` 单独检查方案格式。V14 的正式候选输入需要独立复核状态和原始调用凭证，单独生成的 V15 方案不能作为签收记录。
6. 用 `python socioweave.py write status --s08-run RUN` 和 `write prepare --s08-run RUN` 检查 V14。准备就绪才由 Gemini 组织真实起草、独立复核及必要返修。使用 `write run --s08-run RUN`、`write validate --attempt PATH` 与 `write export --attempt PATH` 验收，保留议题、来源、矩阵、规划、稿件和各次审查凭证。默认原生工具仍调用 Codex CLI，Gemini 可负责组织验收和提供实际外部快照。需要接入现有外部凭证入口时，使用对应阶段的真实请求、响应、模型名、独立调用标识和文件哈希。原标准选题终审、初始矩阵判断及若干原生流程有现行审查模型约束。
7. 验收逐项确认语言缺额没有互补、文章重复和来源冲突可追溯、核心文献七字段能回查、理论解释顺序有实质承接、统一评述实际推导维度、经验结果和反例改变了应变的章节安排。抽查章节与分节连接、矩阵引用、关键主张适用范围、语言库执行和独立返修。定量题另核对统计证据和正式 06 到 V15/V14 的交接，记录接口缺口。

## 恢复

- 检索缺额时看 `topic prepare` 和最近 `checkpoint.json`，限额内用同一引擎按轨续跑。达到预算后记录缺额和真实检索失败的位置。实验预算沿用既有授权文件。正式两阶段各设六批。
- 理论来源缺失时补可定位的经典理论证据。快照或材料凭证不一致时保留原文件，从最早失效的关口恢复。历史运行沿用旧合同，新轨运行使用新 ID；正式历史候选缺运行清单时按原合同处理；本次正式候选已有冻结记录，从当前断点恢复。
- 材料不足保留待补或停止裁决；未通过独立计划审查时保留原评审和矩阵哈希，按修订配额处理。原生登录或模型不可用时记录原始错误，沿支持的外部接口交接，等真实凭证具备后续跑。
- 正式定性候选端到端、成稿与科研质量仍待验收。定量真实运行暂缓。

## 2026-11-29 真实运行与提供方入口

- 运行 ID 为 `formal_selfgov_20261129`，正式 B/light。候选目录为 `00_项目控制/v009_第9版/runs_candidate/formal_selfgov_20261129`，继续保持 `formal_eligible: false`。
- 原生入口默认使用既有 Codex CLI。外部材料用 `qual --external-materials <batch.json>`，同时保留原阶段所需的 `--conversion`、`--framework` 与 `--theory-review`。批次提交 HTTPS 快照、相对文件路径和 SHA-256；材料的语义足够性仍由后续审查判断。
- 矩阵及 V15 编排使用 `resume_writing.py <ID> --mode formal --attempt attempt_001 --external-model <真实模型名>`。脚本等待对应角色的正式收据，并核对请求、模型名和响应哈希。
- V14 用 `socioweave.py write run --s08-run <RUN> --external-agent` 等待章节、摘要或审稿的真实收据。复审调用必须独立并绑定当前正文哈希。当前停在 `chapter_004/request.json`；复用前三章和上游凭证。完整正文独审通过后才验证和导出。
- 11/V007 的适配器由 00/V009 和 07/V014 的调用方用例覆盖。正式候选当前的离线结果、启动失败和恢复点见工作日志。
