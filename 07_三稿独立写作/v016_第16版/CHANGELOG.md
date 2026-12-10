# CHANGELOG — 07_三稿独立写作 / v016_第16版

## v016_第16版（2026-12-10，由写作b.3晋升为默认写作入口）

- **晋升为默认主流程**：更新 `00_项目控制/v005_第5版/module_registry.json` 与 `socioweave.py`，将 `python socioweave.py write` 默认切换至 `v016_第16版/tools/pipeline_b.py`；原 `v014_第14版` 保留为 `write-legacy`。
- **直连上游选题冻结**：新增 `write start <run_id>`、`write status <run_id>` 及 `topic s08 --start-writing` 衔接，只读消费 `runs_candidate/<run_id>` / `runs_dev/<run_id>`，默认输出至独立目录 `runs/writing_v016/<run_id>`。
- **结构库 v3 与语言库 v2**：
  - 文献综述强制按 2–3 个子议题分组设节并展开组内逻辑关系；
  - 定性框架从核心概念内在逻辑自然推演，与后文经验分析章节一一对应，拦截定量式 `命题1/2/3`；
  - 定性经验分析内部按事实还原、机制提炼与对照推演推进，拦截平铺罗列；
  - 清除方法章 `研究边界` 与软免责套话，要求适度学术书面语并拦截直白元话语与讲课式口语过渡；
  - 默认取消大模型文本审查，保留确定性程序底线校验与《中国社会科学》Word 排版。
- **验收**：离线单元测试、TRACE 框架校验、57 项 v009 核心测试与 C02 端到端正文及《中国社会科学》Word 排版全通。
