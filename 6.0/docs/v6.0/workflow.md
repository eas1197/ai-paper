# 6.0C 正式候选运行手册

正式候选支持联网亲历与本地田野两种来源，按所选学科生成问题。联网 3→1，本地 2→1，每题初查 3 篇后进行一次独立横评。胜题交接正式研究，执行九刊检索与 3＋30 去重配置。默认写作入口为 V16，承接冻结设计，生成细纲与正文请求，经程序检查后导出 DOCX。

```bash
python socioweave.py topic funnel study-web --case-source web --discipline 社会学
python socioweave.py topic funnel study-local --case-source local --discipline 社会学 --material path/to/material
python socioweave.py topic handoff study-web
python socioweave.py write start FROZEN_RUN
python socioweave.py write typeset --work-dir runs/writing_v016/FROZEN_RUN
```

初查默认中文 2 篇、英文 1 篇。胜题正式补查中文 19 篇、英文 11 篇。研究设计冻结后才进入 V16。常规篇幅建议为 16,000–20,000 有效正文字符，默认目标 18,000，实际分配参照结构库。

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

## 冻结后的默认写作链（v016 / 写作b.3，直连选题）

S08 冻结完成（并按需完成 `06` 阶段定量或定性材料整理）后，默认进入 **`07_三稿独立写作/v016_第16版`**（原 `写作b.3` 极简流程）：只读接入上游已冻结选题并自动剥离后台审计字段 → 依据[语言库与结构库要求](../../语言库与结构库要求.md)按模块选定结构并出细纲 → 按语言库成文并执行纯程序底线校验（默认不再运行易制造防御性口吻的大模型文本审查）→ 严格按《中国社会科学》版式导出 DOCX。

可在 S08 冻结时直接追加 `--start-writing` 一键启动写作准备，或在冻结后单独调用 `write start`：

```powershell
# 方式一：冻结选题并立即生成写作细纲请求
python socioweave.py topic s08 study_001 --mode formal --start-writing

# 方式二：从已冻结选题（或完成 06 定性材料采集后）接入默认写作流程
$run = '00_项目控制/v009_第9版/runs_candidate/study_001'
python socioweave.py qual --run $run --attempt attempt_001 --conversion conversion.json --framework framework.json --theory-review REVIEW_DIR
python socioweave.py qual --run $run --attempt attempt_001 --matrix findings.json

python socioweave.py write start study_001 --mode formal --target-words 18000
python socioweave.py write status study_001
python socioweave.py write save-outline --work-dir runs/writing_v016/study_001 --outline-json outline.json
python socioweave.py write draft-request --work-dir runs/writing_v016/study_001
python socioweave.py write save-draft --work-dir runs/writing_v016/study_001 --manuscript-md manuscript.md --references-json references.json
python socioweave.py write voice-run --work-dir runs/writing_v016/study_001
python socioweave.py write typeset --work-dir runs/writing_v016/study_001
```

默认模板落实 A4、小四宋体正文、36 字×35 行、带圈上标与逐页重启的原生脚注、五号仿宋注文与规范三线表。标题层级字号、Times New Roman、表格样式和页码为项目排版约定。保留原稿已有中英文题名、摘要和关键词，程序不会补写缺失的英文元信息、著录事实或引文页码。
[官方投稿须知](https://sscp.cssn.cn/tzgg/202502/t20250227_5849425.shtml) · [2026 修订引文注释规定](https://sscp.cssn.cn/tzgg/202502/W020260706368765716569.pdf)

旧版 V15/V14 写作链路保留在 `write-legacy` 与 `plan` 入口中供兼容回溯使用（`python socioweave.py write-legacy status --s08-run $run`）。定量分支沿用 [06 定量分析契约](../../06_数据方法与分析/v004_第4版/模块说明.md)。

[离线验收与案例状态](README.md)

## 全文语言统修

正式新建写作默认启用。启动或接入时可用 `--no-voice-edit` 关闭，历史工作目录沿用原配置。正文保存并通过程序检查后，工作目录生成 `voice_request.json`。有脱敏和数据外发要求时，先核对其中的完整正文。

- 原生路线运行 `python -B socioweave.py write voice-run --work-dir RUN`。沿用已配置的 Codex 提供方，在独立上下文进行一次模型统修。
- 外部路线运行 `python -B socioweave.py write voice-request --work-dir RUN`，将其中的指令和正文交给外部写作者，再用 `python -B socioweave.py write save-voice --work-dir RUN --response RESULT --request-id ID` 接收 JSON 或 Markdown。ID 使用请求返回的值。
- 原稿保留在 `manuscript.md`，候选统修稿为 `manuscript.revised.md`，检查记录为 `voice_check.json`。校验发现编号、数字、引语、引用、表格、公式或篇幅变化时，按差异恢复，再用原请求 ID 接收修复稿。后台使用原有参考文献和证据台账核验，模型只接收正文和通用统修指令。
- 通过结果随原稿、资料和规范哈希绑定。再次运行时可复用，未完成的调用可恢复。正式导出在统修启用时读取通过的统修稿。正常运行只增加一次模型调用。

同一次定性规划先形成 logic_plan，再展开细纲。保存时校验冻结问题、文献共同评述及框架回应，并检查分析维度与经验章节对应。正文继承完整细纲，正式新运行接续一次全文统修和程序保真检查。
