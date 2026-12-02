# AI Paper 6.0C 版本与验收说明

2026-11-30 交付。实现取自开发分支 e5ec229，替换原交付 7040488。

## 同实例端到端离线验收

正式候选 B/light 在同一合成运行中走通现实探索、独立反诘、初查 5 篇、学术初审和设计审查、补查 35 篇、终审、S08 冻结、理论预审、定向采集与经验矩阵、V15 递进规划、V14 分章起草与复核、合成及导出。测试覆盖分章中断后的恢复，合成运行的 `formal_eligible` 保持为 `false`。

从仓库根目录运行 `python -B socioweave.py demo` 重放核心测试，运行 `python -B socioweave.py validate validate` 校验项目框架及 33 张契约表。真实资料、模型独立评审与科研质量仍待验收。

本版回归共 117 项通过、1 项跳过，覆盖 v009 总控、V14/V15 写作、定性与定量 06、05 研究问题及原生文献接口。框架校验通过。

- [上一轮交付备份](https://github.com/eas1197/ai-paper/tree/ai-paper-6.0-delivery-backup-7040488)
- [开发任务书、日志与模拟产物备份](https://github.com/eas1197/ai-paper/tree/ai-paper-6.0c-development-archive-e5ec229/docs/v6.0)
- [正式运行手册](workflow.md)

## 2026-11-29 教育实测

- 运行：`v6_edu_light_20261129_001`，研究路线 B、轻审策略 light。
- 研究问题：学校统一安排晚自习后，不同家庭背景学生的校外补习投入与升学机会差距是缩小了，还是扩大了？
- 文献矩阵：10 条合并记录。轻审判断值得研究，但缺少能够区分校内学习支持与转向周末补习两种过程的本地经验证据。
- 状态：`materials_pending`。未冻结 S08、未生成论文，不把前置学术审查视为实证通过。
- 本地阶段记录 SHA-256：1941d962112a791cb0c96e5d309b5fc07bf80ae422c3eff69752c73dba61badd。
- 本地合并文献矩阵 SHA-256：92081467f64c297a37b5a5f9431510d0e6a8463c72e32c3aaab119409d43e740。

## 定性研究示例

《谁决定了下班时刻？》的本地运行 `v6_qual_open_20261128_003` 已有 S08 状态 frozen、定性材料、经验矩阵及 Word 文稿。保存的 V14 独立复审响应判定 revise，不能把导出的文稿视为最终独立验收通过。

- S08 文件 SHA-256：344862fcb5125f49aacec01d4786b90bc52154fedf4d5ab141e6b149eb999744。
- Word 文件 SHA-256：89cc02c5cfa2589ce13aaef57bac347336e127e80bbc436ea0c44626c2644389。
