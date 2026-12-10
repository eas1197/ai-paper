# 6.0C 正式候选运行手册

新建正式自主选题使用 `python socioweave.py topic funnel study001`。至少核验 30 条公开个人亲历，覆盖至少 5 个生活领域，从至少 10 个问题中筛 5 题，再由独立评阅者一次比较五题并选 2 题。
两题各初查中文 2 篇、英文 1 篇，独立比较后自主定题。胜题自动进入 `runs_candidate`，三篇回执原样复用。完成独立学术与材料设计意见记录后，仅对胜题补查 30 篇（中文 19 篇、英文 11 篇），最终共 33 篇并跨阶段去重。运行目录保留材料、全部候选、分轮横评、检索与备选题记录。

以下手工入口供原有运行和明确指定议题的兼容操作。旧正式候选 B/light 初查 5 篇、补查 35 篇。国内题默认初查中文 3 篇、英文 2 篇，补查中文 22 篇、英文 13 篇。国际或跨国议题可在初始化时用 `--literature-allocation allocation.json` 提供分配和学术理由。跨阶段去重。实验模式使用 `--mode dev`，初查和补查各 5 篇，完整实验论文可在初始化时加 `--full-paper`。

以下命令展示正式接口。运行时以 `prepare` 返回的阶段、凭证要求和 `next_track` 为准。批次与报告由实际检索或独立审查产生。

```powershell
python socioweave.py topic init study_001 --mode formal --research-route B --review-policy light --theme "研究议题"
python socioweave.py topic prepare study_001 --mode formal
python socioweave.py topic research study_001 --mode formal --report research_packet.json
python socioweave.py topic initial study_001 --mode formal --external-batch initial_batch.json
python socioweave.py topic review study_001 --mode formal --report preliminary_review.json
python socioweave.py topic review study_001 --mode formal --report design_review.json
python socioweave.py topic supplemental study_001 --mode formal --external-batch supplemental_batch.json
python socioweave.py topic review study_001 --mode formal --report final_review.json
python socioweave.py topic status study_001 --mode formal
python socioweave.py topic s08 study_001 --mode formal
```

每份审查前重新运行 `prepare`。外部文献批次使用 `external_snapshot_v1`，从同阶段第二批起加 `--resume`。独立审查凭证绑定当前请求、响应及文件哈希。新版漏斗登记核心学术问题、经验问句和场域。中间审核记录事实问题、实质论证问题、一般改进建议和证据边界；普通设计或材料缺口不阻断后续工作。需要修改核心问题时保留研究者的学术理由和前后对照。真实性与诚信疑点须提出可以复核的依据。正式终审判断学术价值、材料可行性与结论边界，并满足标准社会学门禁。只有状态达到 `s08_ready` 才执行冻结。材料待核或检索缺额时，保留原运行、批次与检查点。

## 冻结后的定性链

设计审查前按材料接口取得初步可行性证据。S08 后核对理论来源与竞争解释，取得独立理论审查凭证，再按框架定向采集。V15 方案独审通过后进入 V14，按章起草、审查与程序合成，完成全文复核后导出。每阶段沿用同一运行 ID。

```powershell
$run = '00_项目控制/v009_第9版/runs_candidate/study_001'
python socioweave.py qual --run $run --attempt attempt_001 --conversion conversion.json --framework framework.json --theory-review REVIEW_DIR
python socioweave.py qual --run $run --attempt attempt_001 --matrix findings.json
python '00_项目控制/v009_第9版/tools/resume_writing.py' study_001 --mode formal --attempt attempt_001
python socioweave.py write status --s08-run $run
python socioweave.py write prepare --s08-run $run
python socioweave.py write run --s08-run $run
python socioweave.py write validate --attempt ATTEMPT_PATH
python socioweave.py write export --attempt ATTEMPT_PATH
```

写作状态允许时才启动草稿或导出。默认同时交付 Markdown 和《中国社会科学》体例的 DOCX，不需添加 `--word`。可用 `--word author_date` 选用作者—年份模板。
默认模板落实 A4、小四宋体正文、36 字×35 行、带圈上标与逐页重启的原生脚注、五号仿宋注文。标题层级字号、Times New Roman、表格样式和页码为项目排版约定。保留原稿已有中英文题名、摘要和关键词，程序不会补写缺失的英文元信息、著录事实或引文页码。
[官方投稿须知](https://sscp.cssn.cn/tzgg/202502/t20250227_5849425.shtml) · [2026 修订引文注释规定](https://sscp.cssn.cn/tzgg/202502/W020260706368765716569.pdf)

`ATTEMPT_PATH` 使用本次写作输出的实际路径。理论修订需要重新独审并按新有效版本接续。定量分支沿用 [06 定量分析契约](../../06_数据方法与分析/v004_第4版/模块说明.md)，真实定量交接仍待验收。

[离线验收与案例状态](README.md)
