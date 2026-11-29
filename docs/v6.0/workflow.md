# 6.0C 工作手册

统一入口为仓库根目录 `socioweave.py`；6.0C 使用现行 v009 研究引擎和 V14/V15 写作链，不增加平行控制器。

| 阶段 | 交付与门禁 |
| --- | --- |
| 现实观察与选题孵化 | 可定位的真实线索、事件比较、独立反诘；定量与定性分轨；核心问题与具体设计分开 |
| 文献初查与补查 | 原九刊真实来源核验、去重与理论对话；实验规模 5+5，正式候选按现行配置 |
| 6.0C 轻审 | 一次独立三问审查：值得研究、材料可行、结论边界；保留真实报告与凭证 |
| S08 | 只有原门禁通过才冻结问题、方法、设计及证据 |
| 定量 / 定性 | 定量按既有 06/v004 统计契约；定性由 06/v005 采集、构造经验矩阵、独立复审 |
| 写作 | V15 规划、V14 接收已验收分析成果；语言库、主张证据、正文检查与独立复核 |
| 交付 | 只有满足实际门禁才导出正式合同允许的成果；候选、实验、正式状态分开 |

## 运行方式

离线体验请使用 README 中的 demo。真实运行需实际模型与联网取证权限，以下命令展示接口顺序，报告和批次文件必须来自真实执行，不能直接用示例文件冒充证据。

```bash
python socioweave.py topic init edu_study_001 --mode dev --research-route B --review-policy light --theme "教育与阶层" --full-paper
python socioweave.py topic prepare edu_study_001
python socioweave.py topic research edu_study_001 --report research_packet.json
python socioweave.py topic initial edu_study_001 --external-batch initial_batch.json
python socioweave.py topic supplemental edu_study_001 --external-batch supp_batch.json
python socioweave.py topic prepare edu_study_001
python socioweave.py topic review edu_study_001 --report light_review.json
python socioweave.py topic status edu_study_001
# 只有状态允许时：
python socioweave.py topic s08 edu_study_001
```

外部快照批次需遵循 `external_snapshot_v1` 契约；Codex 原生路径仍由原入口支持。独立调用记录不能由同一生产会话自报替代。

定性与定量各自保留原输入合同，参考对应命令帮助：

```bash
python socioweave.py qual --help
python socioweave.py plan --help
python socioweave.py write --help
python socioweave.py validate validate
```

- `materials_pending`：继续核实材料或依原规则转换情境；不跳过冻结。
- 预算、返修次数、审查状态及证据哈希须保留；技术测试不等同学术放行。
- 公开数据须合法取得；不发布账号、私有材料及原始个案日志。

[实测状态](README.md)
