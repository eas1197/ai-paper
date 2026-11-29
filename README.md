# 社研经纬 · SocioWeave

> **全自动社会科学知识生产与论文写作开源引擎**  
> *An End-to-End Open-Source Engine for Automated Social Science Knowledge Production & Academic Writing*

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-green.svg)](https://www.python.org/)
[![Core Dependency](https://img.shields.io/badge/Core-Pure%20Python%20Stdlib-brightgreen.svg)](#安装与环境要求)

**社研经纬（SocioWeave）** 是一套面向社会科学研究的端到端开源自动化引擎，致力于打通从**学术期刊范式学习、自主选题与研究设计、文献与现实资料采集、定量与质性实证分析，到中文学术论文自动起草、质量复核与投稿适配**的完整知识生产闭环。

---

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
    BASE["公共知识底座 01–03｜期刊库、文章结构、学术语言"]
    A["现实观察与自主选题 00 / 05"]
    B["文献检索与理论深化 04 / 11"]
    C{"学术价值与材料可行性审查"}
    D["S08 研究设计冻结"]
    R["补证、返修或保留待研究"]
    E{"06 研究方法分流"}
    Q["定量研究｜数据处理、统计建模、稳健性分析"]
    T["定性研究｜材料核验、编码、经验矩阵"]
    W["07 V15 写作规划与 V14 正文生成"]
    V{"独立质量复核"}
    S["08 多稿评审与优选（可选）"]
    F["论文交付｜规范文稿、证据台账与 DOCX"]
    P["09 期刊投稿适配（可选）"]

    BASE -.研究范式.-> A
    A --> B --> C
    C -->|通过| D --> E
    C -->|待核或返修| R
    R -.继续深化.-> B
    E -->|定量| Q
    E -->|定性| T
    Q --> W
    T --> W
    BASE -.结构与语言规则.-> W
    W --> V
    V -->|修改| W
    V -->|单稿通过| F
    V -->|多稿模式| S --> F
    F -.按需启用.-> P

    classDef resource fill:#ede9fe,stroke:#8b5cf6,color:#312e81
    classDef research fill:#e0f2fe,stroke:#0284c7,color:#0c4a6e
    classDef gate fill:#fef3c7,stroke:#d97706,color:#78350f
    classDef analysis fill:#dcfce7,stroke:#16a34a,color:#14532d
    classDef writing fill:#e0e7ff,stroke:#6366f1,color:#312e81
    classDef delivery fill:#d1fae5,stroke:#059669,color:#064e3b
    classDef optional fill:#f1f5f9,stroke:#94a3b8,color:#334155,stroke-dasharray:5 3

    class BASE resource
    class A,B,D research
    class C,E,V gate
    class Q,T analysis
    class W writing
    class F delivery
    class R,S,P optional
```

**架构原则：** 01–03 模块构成可反复复用的公共知识底座；每篇研究独立完成选题、文献、设计与分析。6.0C 是冻结前的可选轻审策略，S08 之后进入相应研究方法和 V14/V15 写作流程。全流程由 00 项目控制统一调度，10 共享证据与契约提供 33 张标准数据契约表及 SHA-256 证据追踪；12 参考项目与迁移提供配套支持。未通过门禁的研究不强行进入论文交付。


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

以下命令无需 AI、无需联网或 API 密钥，仅用于展示核心功能和验证软件契约，并非真正开展研究或生成论文：

```bash
git clone https://github.com/eas1197/ai-paper.git
cd ai-paper

# 1. 一键运行离线端到端演示与核心单元测试
python socioweave.py demo

# 2. 校验全部 13 个模块与 33 张标准数据契约表
python socioweave.py validate

# 3. 统计项目代码规模与静态检查
python socioweave.py audit

# 4. 生成定量或定性研究选题孵化任务
python socioweave.py incubate --topic "教育与阶层" --paradigm quant
```

### 两种研究运行模式

系统按研究运行模式设置文献检索规模，均沿用相同的证据真实性、相关性与去重要求。

| 模式 | 启动参数 | 文献初查 | 文献补查 | 合并去重目标 |
| --- | --- | ---: | ---: | ---: |
| 实验模式 | `--mode dev`（默认） | 5 篇 | 5 篇 | 10 篇 |
| 正式候选模式 | `--mode formal` | 5 篇 | 35 篇 | 40 篇 |

实验模式用于快速验证研究流程；正式候选模式用于正式规模的文献核验与研究设计。35 篇是补查目标，不包含此前已通过核验的 5 篇初查文献。数量达标不等于学术审查通过。

```bash
# 实验模式（5+5）：可显式要求完整实验论文
python socioweave.py topic init demo_001 --mode dev --research-route B --review-policy light --theme "教育与阶层" --full-paper

# 正式候选模式（5+35）
python socioweave.py topic init formal_001 --mode formal --theme "教育与阶层"
```

正式候选运行的后续 topic 命令也须指定 `--mode formal`。注意：`--full-paper` 仅用于实验模式，不会自动提高文献数量。中文七刊与英文两刊分别记账。初查中文 3 篇、英文 2 篇，正式补查中文 22 篇、英文 13 篇，实验补查中文 3 篇、英文 2 篇。正式候选使用标准审查，真实端到端验收见[研究与写作交接](docs/v6.0/RESEARCH_WRITING_HANDOFF.md)。

### 全流程调度命令示例

```bash
# 初始化一项新研究并按阶段推进选题、文献资料采集、评审与研究设计定稿
python socioweave.py topic init edu_study_001 --mode dev --research-route B --review-policy light --theme "教育与阶层"
python socioweave.py topic prepare edu_study_001
python socioweave.py topic research edu_study_001 --report research_packet.json
python socioweave.py topic initial edu_study_001 --external-batch initial_batch.json
python socioweave.py topic supplemental edu_study_001 --external-batch supp_batch.json
python socioweave.py topic review edu_study_001 --report review.json
```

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

1. **《谁决定了下班时刻？》**（都市通勤与职场时间边界研究）：跑完从选题孵化、文献与公开案例资料搜集、定性分析、论文自动起草、多轮审校返修到规范 Word 成稿导出的全流程。
2. **《教育与阶层：统一晚自习与校外补习差距》**（教育不平等实证研究）：跑完选题构建、10 篇国际社会学顶刊（ASR/AJS）文献检索整理与研究设计评审流程。

---

## 开源许可

本项目采用 [MIT License](LICENSE) 开源发布。
