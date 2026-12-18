# 社研经纬 · SocioWeave

> **全自动社会科学知识生产与论文写作开源引擎**  
> *An End-to-End Open-Source Engine for Automated Social Science Knowledge Production & Academic Writing*

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-green.svg)](https://www.python.org/)
[![Core Dependency](https://img.shields.io/badge/Core-Pure%20Python%20Stdlib-brightgreen.svg)](#安装与环境要求)

**社研经纬（SocioWeave）** 是一套面向社会科学研究的端到端开源自动化引擎，致力于打通从**学术期刊范式学习、自主选题与研究设计、文献与现实资料采集、定量与质性实证分析，到中文学术论文自动起草、质量复核与投稿适配**的完整知识生产闭环。

---

## AI-Paper 6.0C 与 V16

正式候选支持联网亲历与本地田野两种来源，按所选学科生成问题。联网 3→1，本地 2→1，每题初查 3 篇后进行一次独立横评。胜题交接正式研究，执行九刊检索与 3＋30 去重配置。默认写作入口为 V16，承接冻结设计，生成细纲与正文请求，经程序检查后导出 DOCX。

[2026-12-10 更新说明与版本路径](CHANGELOG_2026-12-10.md) · [语言库与结构库要求](语言库与结构库要求.md) · [版本与验收说明](docs/v6.0/README.md) · [运行手册](docs/v6.0/workflow.md)

## 三个功能方向

- **选题模块**从联网或本地经验材料发现、比较和筛选研究问题。
- **评判模块**处于研究构想阶段，尚未开发、尚未启用。未来可探索文献及引用网络、论文论证重构、理论命题网络、假设发现、形式化推理与潜在学术贡献评价。见[评判模块版本索引](13_评判/版本索引.md)。
- **写作模块**由 V16 承接冻结研究，生成论证大纲、细纲和正文，并接续全文语言统修。

## 核心功能模块

1. **期刊库与学术范式学习**（`01_投稿期刊库` / `02_文章结构学习` / `03_学术语言学习`）
   - 沉淀目标期刊规范、权威论文篇章结构拆解与中文社科学术语体特征库，作为一次性构建、多篇研究持续复用的公共知识底座。
2. **自主选题孵化与研究设计**（`00_项目控制/v009_第9版/tools/topic_incubator.py`、`05_研究问题与假设`）
   - 支持**定量研究**（核心结果变量 + 主效应/中介/调节路径）与**定性研究**（过程机制/行动策略/规则运作）双轨建模，将简洁的研究问题与完整研究设计结构化输出。
3. **文献与现实资料自动采集**（`04_议题文献与现实` / `11_文献采集适配` / `10_共享证据与契约`）
   - 对接公开学术元数据接口（OpenAlex / Crossref）与本地文献库，自动完成摘要筛选、全文整理、证据提取与标准化入库。
4. **定量与质性实证分析调度**（`06_数据方法与分析`）
   - 定量路径支持衔接 CFPS / CGSS 等社会调查微观数据进行统计建模与稳健性检验；定性路径支持二手访谈、网络文本与公开案例的结构化证据矩阵构建。
5. **论文自动起草、复核与投稿适配**（`07_三稿独立写作` / `08_检查评审与筛选` / `09_可选投稿适配`）
   - 结合研究证据包与中文社科语体规则自动生成结构完整的学术论文（支持单稿与多稿评审模式），执行引文与数值一致性核对、学术语言复核，并支持导出规范排版 Word（`.docx`）及按目标期刊格式适配。

---

## 系统架构

```mermaid
flowchart TD
    A["联网亲历 · 3 个候选"] --> C["分学科选题 · 每题初查 3 篇"]
    B["本地田野 · 2 个候选"] --> C
    C --> D["一次独立横评 · 选 1 题"]
    D --> E["正式交接 · 九刊 3＋30 去重"]
    E --> F["研究审查与设计冻结"]
    F --> G["定量分析"]
    F --> H["定性分析"]
    G --> I["V16 论证大纲、细纲与正文请求"]
    H --> I
    I --> V["独立全文语言统修 · 默认一次"]
    V --> J["保真与程序核验 · 引注、书目与篇幅"]
    I -.关闭统修及历史运行.-> J
    J --> K["DOCX 导出"]
```


---

## 安装与环境要求

- **运行环境**：Python 3.10 及以上（Windows / Linux / macOS）。
- **核心引擎**：基于 **Python 标准库** 实现，无需安装第三方依赖即可直接运行全流程演示、契约校验与核心单元测试。
- **可选扩展依赖**（按需安装，用于导出 Word 或运行微观调查数据统计回归）：
  ```bash
  pip install python-docx
  pip install pandas numpy statsmodels pyreadstat
  ```

---

## 快速上手

### AI 运行环境（真实研究必需）

本项目是 **AI 驱动的科研工作流**，不是脱离大模型即可自动写作的传统程序。Python 负责调度、证据核验、状态管理、研究契约及写作门禁；AI 负责现实观察、理论思考、文献研读、分析、论文起草和独立学术审查。

| 使用场景 | 是否需要 AI | 环境要求 |
| --- | --- | --- |
| 离线演示与测试 | 否 | Python 3.10+，内置测试样例 |
| 真实研究与论文写作 | 是 | 能联网检索的 AI 执行环境和独立审查调用 |

**推荐实际使用方式：Codex CLI。** 安装并使用已有 ChatGPT 账号登录 Codex，在 Codex 中打开本仓库，由 AI 按[研究运行手册](docs/v6.0/workflow.md)执行各阶段，程序接收并核验实际搜索与审查凭证。现有 Codex 原生路径可使用 ChatGPT 登录，无需另行配置付费 API 密钥；模型调用仍受账号权益、额度及网络环境约束。

也支持通过现有外部提供方契约导入可追溯的检索快照和独立智能体回执，但须由真实 AI 执行并提供合法来源、完整凭证；不能用测试夹具代替研究。

### 离线快速体验

以下命令无需 AI、无需联网或 API 密钥，仅用于展示核心功能和验证软件契约：

```bash
git clone https://github.com/eas1197/ai-paper.git
cd ai-paper

# 1. 一键运行离线端到端演示与核心单元测试
python socioweave.py demo

# 2. 校验全部 13 个模块与 33 张标准数据契约表
python socioweave.py validate validate

# 3. 统计项目代码规模与静态检查
python socioweave.py audit

# 4. 生成定量或定性研究选题孵化任务
python socioweave.py incubate --topic "教育与阶层" --paradigm quant
```

### 生产入口

```bash
python socioweave.py topic funnel study-web --case-source web --discipline 社会学
python socioweave.py topic funnel study-local --case-source local --discipline 社会学 --material path/to/material
python socioweave.py topic handoff study-web
python socioweave.py write start FROZEN_RUN
python socioweave.py write typeset --work-dir runs/writing_v016/FROZEN_RUN
```

V16 定性细纲先展开研究问题，再以分节思路和论证单元组织材料及来源。正文段落按论证组织，独立功能章使用统一名称。常规建议为 16,000–20,000 有效正文字符，默认按 18,000 规划，各章使用比例式分配。完整交接命令见[运行手册](docs/v6.0/workflow.md)。

正式新建写作默认在原稿验收后启用一次独立全文语言统修。原生提供方使用 `write voice-run`，外部写作者可取得同一语义请求并交回结果。启动时用 `--no-voice-edit` 关闭。详细步骤见[运行手册](docs/v6.0/workflow.md)。

### Python 模块调用示例

```python
import socioweave

inc = socioweave.load_incubator()
card = {
    "paradigm": "quant",
    "theory_origin": "Effectively Maintained Inequality (Lucas, 2001)",
    "verified_change": "学校统一安排晚自习后的学生校外补习时长记录",
    "research_question": "学校统一安排晚自习后，不同家庭背景学生的校外补习差距会缩小吗？",
    "research_design": {
        "relation_type": "moderation",
        "core_outcome": "每周校外付费补习小时数",
        "competing_explanations": ["校内督学替代平日补习", "优势家庭转向周末补习"],
        "comparison_axis": "实施前后按家庭经济背景分层比较",
        "outcome_observation": "统计全周校外付费补习时长",
    },
    "next_distinguishing_evidence": ["核对实施前后全周补习记录"],
    "recommendation": "adopt",
    "statements": [{"text": "家庭背景调节统一晚自习对全周补习时长的影响。", "kind": "testable_proposition"}],
    "explanatory_score": 5,
    "feasibility_score": 4,
}
assert inc.validate_question_card(card, paradigm="quant") is True
ranked = inc.rank_cards([card])
print(ranked["recommended_primary"]["research_question"])
```

---

## 仓库目录结构

| 目录 / 文件 | 功能说明 |
| :--- | :--- |
| `socioweave.py` | 统一命令行入口（`demo` / `validate` / `audit` / `incubate` / `topic` / `qual` / `write` / `plan`）与 Python API |
| `00_项目控制/` | 全局流水线编排、状态管理、选题孵化器与核心自动化测试 |
| `01_投稿期刊库/` | 社会科学核心期刊元数据与体例规则库 |
| `02_文章结构学习/` | 权威期刊论文篇章结构拆解与模板库 |
| `03_学术语言学习/` | 中文社科学术表达与语体特征规则库 |
| `04_议题文献与现实/` | 研究议题定位、文献综述矩阵与现实线索整理 |
| `05_研究问题与假设/` | 研究问题定题、理论假设与变量设计 |
| `06_数据方法与分析/` | 定量统计建模与定性材料分析、证据矩阵构建 |
| `07_三稿独立写作/` | 论文写作规划、分节自动起草、质量复核与 Word 导出 |
| `08_检查评审与筛选/` | 多维学术评审与成稿筛选 |
| `09_可选投稿适配/` | 目标期刊格式适配与投稿准备 |
| `10_共享证据与契约/` | 跨模块标准数据结构与证据契约 |
| `11_文献采集适配/` | 公开学术元数据与本地文献采集适配器 |
| `LICENSE` | MIT 开源许可证 |

完整历史迭代备份保留于 [`archive/dev-history-20261129`](../../tree/archive/dev-history-20261129) 分支。

---

## 实践案例

1. **《谁决定了下班时刻？》**已导出 Word，独立复审要求返修。
2. **《教育与阶层：统一晚自习与校外补习差距》**完成实验规模文献初查与补查，材料仍待核实。两例的证据定位见[版本与验收说明](docs/v6.0/README.md)。

---

## 开源许可

本项目采用 [MIT License](LICENSE) 开源发布。

同一次定性规划先形成 logic_plan，再展开细纲。保存时校验冻结问题、文献共同评述及框架回应，并检查分析维度与经验章节对应。正文继承完整细纲，正式新运行接续一次全文统修和程序保真检查。
