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
flowchart LR
    A[期刊结构与学术语言底座<br/>01–03 模块] --> B[自主选题与研究设计<br/>00 / 04 / 05 模块]
    B --> C[文献与现实资料采集<br/>04 / 11 模块]
    C --> D{方法分流<br/>06 模块}
    D -->|定量实证| E1[微观调查数据统计分析]
    D -->|质性研究| E2[定性材料编码与证据矩阵]
    E1 --> F[论文自动起草与复核<br/>07 / 08 模块]
    E2 --> F
    F --> G[规范论文成稿 DOCX<br/>& 期刊投稿适配 09 模块]
```

全流程由 `00_项目控制` 统一调度，通过 `10_共享证据与契约` 中的 33 张标准数据契约表连接上下游阶段，支持断点续跑与结果复现。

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

克隆仓库后，无需配置 API 密钥即可在本地直接运行演示与校验：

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
python socioweave.py topic init formal_001 --mode formal --research-route B --review-policy light --theme "教育与阶层"
```

正式候选运行的后续 topic 命令也须指定 `--mode formal`。注意：`--full-paper` 仅用于实验模式，不会自动提高文献数量。正式候选的 35 篇补查规则已实现；当前 V14 定性写作入口仍限于实验级运行，正式规模的完整论文交付尚待端到端验收。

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
