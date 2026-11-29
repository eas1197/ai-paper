# 社研经纬 · SocioWeave

> **全自动、可追溯的社会科学知识生产与论文写作开源引擎**  
> *An Auditable, End-to-End Open-Source Engine for Social Science Knowledge Production & Academic Writing*

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-green.svg)](https://www.python.org/)
[![Core Dependency](https://img.shields.io/badge/Core-Pure%20Python%20Stdlib-brightgreen.svg)](#安装与环境要求)

**社研经纬（SocioWeave）** 是一套面向社会学及广义社会科学的开源全链路研究与写作基础设施。它针对大语言模型在学术研究中常见的**“伪造文献与事实”“防御性收缩成琐碎窄题”“证据与结论脱节”“AI 八股套话”**四大顽疾，构建了基于 **SHA-256 证据链锁定 + 定量/定性双轨孵化 + 6.0C 单次轻审门禁 + 实质性写作复核** 的可复现研究工作流。

---

## 核心特性（5 大独立功能模块）

1. **双轨研究问题孵化与抗防御性收缩门禁**（[`00_项目控制/v009_第9版/tools/topic_incubator.py`](00_项目控制/v009_第9版/tools/topic_incubator.py)）
   - 内置 5 类社会学问题演化算子（边界反转、阶段转换、成本承担者转换、隐性成本转向、同规分化）。
   - 显式区分**定量轨**（单一核心结果 + 主效应/中介/调节）与**定性轨**（过程/行动策略/规则运作），分离“简洁主问题”与“研究设计”，从机制上禁止仅靠堆砌限定词的防御性收缩（`narrow_scope_only`）。
2. **6.0C 证据驱动编排与单次三问轻审**（[`00_项目控制/v009_第9版/tools/staged_topic.py`](00_项目控制/v009_第9版/tools/staged_topic.py)）
   - 将**程序硬保防造假**（原始网页快照、文献摘要逐字核验、SHA-256 指纹回放）与**学术价值判断**彻底解耦。
   - 在 `6.0C`（`--review-policy light`）模式下，砍掉冗长的前置连环审讯，在补查文献与核验材料后通过唯一一次独立三问把关（**值不值得写、手头材料够不够、结论能到哪里**）完成研究设计冻结（`S08`）。
3. **定性材料取证与结构化证据矩阵**（[`06_数据方法与分析/v005_第5版/tools/qual_materials.py`](06_数据方法与分析/v005_第5版/tools/qual_materials.py)）
   - 支持二手访谈、网络定性文本与公开事件材料的回执登记、防篡改校验与逐条证据矩阵构建；同时保留基于 CFPS/CGSS 的定量分析适配接口（`06_数据方法与分析/v004_第4版`）。
4. **中文社科写作规划、8 问实质复核与语言门禁**（[`07_三稿独立写作/v014_第14版`](07_三稿独立写作/v014_第14版) & [`v015_第15版`](07_三稿独立写作/v015_第15版)）
   - 基于 20 篇权威期刊全文结构拆解与 33 项语体特征，内嵌 **7 条作者反馈写作原则**、**8 项实质性审稿问题（含章节互换检验）**及 **`L06` 防御性自反套话正则拦截**，支持一键导出规范排版 Word（`.docx`）。
5. **TRACE 全链路审计与可复现契约**（[`00_项目控制/v005_第5版/tools/project.py`](00_项目控制/v005_第5版/tools/project.py)）
   - 跨阶段输入输出哈希绑定、随机种子锁定、上游变更自动触发下游失效校验，确保每一步研究结论均可回溯至原始来源。

---

## 系统架构

```mermaid
flowchart LR
    A[宽题 / 现实观察] --> B[双轨选题孵化<br/>topic_incubator.py]
    B --> C[文献与理论核验<br/>ASR/AJS + 核心七刊]
    C --> D[6.0C 单次三问轻审<br/>staged_topic.py]
    D -->|防造假哈希 + S08 冻结| E{方法分流}
    E -->|定量| F1[06/v004 统计与稳健性分析]
    E -->|定性| F2[06/v005 材料回执与证据矩阵]
    F1 --> G[07/v015 写作规划<br/>+ 07/v014 写作与 8 问复核]
    F2 --> G
    G --> H[规范学术文稿 & DOCX 交付]
```

---

## 安装与环境要求

- **运行环境**：Python 3.10 及以上（Windows / Linux / macOS 均可）。
- **核心引擎**：**纯 Python 标准库零第三方依赖**，克隆仓库即可直接运行全部核心编排、校验与测试。
- **可选扩展依赖**（仅在导出 Word 或运行定量微数据统计时需要）：
  ```bash
  pip install python-docx          # 导出排版 Word (.docx)
  pip install -r 06_数据方法与分析/v004_第4版/requirements.txt  # 可选定量统计分析
  ```

---

## 快速上手（30 秒离线体验）

克隆仓库后，无需任何 API 密钥即可运行完整离线演示与核心测试：

```bash
git clone https://github.com/eas1197/ai-paper.git
cd ai-paper

# 1. 运行 30 秒离线端到端演示（选题孵化 + 抗收缩门禁 + 写作检测 + 38 项核心单测）
python socioweave.py demo

# 2. 运行原创代码统计与 AST 安全静态审计（零 eval/exec）
python socioweave.py audit

# 3. 生成定量/定性分轨研究问题孵化 Prompt
python socioweave.py incubate --topic "教育与阶层" --paradigm quant
```

### 真实研究全流程命令示例（6.0C 单次轻审模式）

```bash
# 初始化一个 6.0C 轻量单次审查研究运行
python socioweave.py topic init edu_study_001 --mode dev --research-route B --review-policy light --theme "教育与阶层"

# 依次推进：准备探索包 -> 录入探索 -> 文献初查 -> 文献补查 -> 准备轻审 -> 录入三问轻审 -> S08 冻结
python socioweave.py topic prepare edu_study_001
python socioweave.py topic research edu_study_001 --report research_packet.json
python socioweave.py topic initial edu_study_001 --external-batch initial_batch.json
python socioweave.py topic supplemental edu_study_001 --external-batch supp_batch.json
python socioweave.py topic review edu_study_001 --report light_review.json
python socioweave.py topic s08 edu_study_001
```

### 第三方 Python 程序调用示例

```python
import socioweave

inc = socioweave.load_incubator()
verdict = inc.validate_revision_step({
    "trigger": "counterexample",
    "mode": "narrow_scope_only",
    "prior_question": "学校统一安排晚自习后，不同家庭背景学生的补习差距会缩小吗？",
    "question_changed": True,
    "revised_question": "某省非寄宿初二学生的补习差距会缩小吗？",
    "reason": "排除寄宿学生",
})
assert verdict["allowed"] is False  # 自动拦截防御性收缩
```

---

## 仓库目录说明

`main` 分支仅保留当前生产与 6.0C 最新流程及其实际依赖的兼容模块；完整历史演化记录与早期实验备份已归档至 [`archive/dev-history-20261129`](../../tree/archive/dev-history-20261129) 分支。

| 目录 / 文件 | 职责说明 |
|---|---|
| `socioweave.py` | 统一 CLI 入口、离线演示（`demo`）、安全与代码审计（`audit`）及 Python 调用接口 |
| `00_项目控制/v009_第9版/` | 选题孵化器（`topic_incubator.py`）、6.0C 轻审总控（`staged_topic.py`）与 38 项单元测试 |
| `01_投稿期刊库/v003_第3版/` | 核心期刊元数据与约束资源库 |
| `02_文章结构学习/v005_第5版/` | 权威社科论文全文结构拆解与写作架构 2.1 |
| `03_学术语言学习/v005_第5版/` | 学术语体特征库与规范表达规则 |
| `04_议题文献与现实/v012_第12版/` | 议题定位与文献矩阵契约 |
| `05_研究问题与假设/v008_第8版/` | 研究问题冻结、假设与控制变量因果台账 |
| `06_数据方法与分析/v004–v005/` | 定量统计分析（v004）与定性材料取证/证据矩阵（v005） |
| `07_三稿独立写作/v014–v015/` | 结构化写作引擎、7 条写作原则、8 问复核、L06 套话检测与写作规划 |
| `08–11_支撑模块/` | 评审筛选、投稿适配、共享证据契约与多源文献采集适配 |
| `LICENSE` | MIT 开源许可证 |

---

## 真实应用案例

1. **《谁决定了下班时刻？》**（都市通勤与职场时间边界定性研究）：完成真实公开案例取证、10 篇权威文献核验、`S08` 冻结、定性证据矩阵、独立审稿返修与规范 Word 定稿导出。
2. **《教育与阶层：统一晚自习与校外补习差距》**（6.0C 单次轻审实测）：完成 10 篇 ASR/AJS 顶刊实证文献核验与 1 轮三问独立轻审，准确识别本土数据缺口并执行 `materials_pending` 防越界保护。

---

## 安全与开源合规

- **无恶意代码与后门**：核心模块全量基于 Python 标准库实现，无动态 `eval`/`exec` 执行，所有外部模型与网络调用均显式留存原始日志与 SHA-256 回执。
- **开源许可**：本项目采用 [MIT License](LICENSE)，全部核心代码均为自主原创开发，无任何第三方许可证冲突。
