# AI-Paper 7.0 开发预览 · 2026-12-18

唯一状态入口。发布快照来自本地 dev/v7.0-product 的 e53e3ae，父基线 e556bed。原始委托仅留在本地。仅限工程开发和离线验收。

| 编号及原文章节 | 状态 | 证据 |
|---|---|---|
| V7-01 二至四，原树保护与继承 | 已审计，保留未确认项 | baseline.txt、inventory.json、protection.json、FEATURE_MATRIX.md |
| V7-02 五、六，架构设计 | 已实施 | ARCHITECTURE.md、DECISIONS.md |
| V7-03 四、五，核心迁移 | 兼容布局，部分历史验收未通过 | core/engine、regression.json |
| V7-04 七，统一入口 | 产品接口已可用，旧命令仍保留 | server.py、backend/engine.py、socioweave.py、service-tests.txt |
| V7-05 六，前端 | 可操作预览，仍有下列限制 | frontend、browser.json、screens |
| V7-06 六（九），评判 | 已保留构想和规划入口，未开发算法 | 13_评判、研究构想、screens/evaluation.png |
| V7-07 八，开发制度 | 已建立 | 根 AGENTS.md、GEMINI.md、DEVELOPMENT.md |
| V7-08 九、十，回归与交付 | 部分通过，尚不能标正式发布 | TESTING.md、README.md |


## 最新验收和接续

本轮仅处理历史回归、外部智能体接管、API 预留。独立完整回归 363 项，358 通过，4 项因私人原件缺失报错，1 项按原规则跳过。原 22 项中 18 项在独立环境通过，另 4 项使用本机哈希匹配的原件定向复测通过。控制 V006 使用隔离 TEST 契约，不替代真实科研记录。未变更科研逻辑。

逐项见 control-results.md、g5-results.md 和 regression.json。新增接管实测见 handoff-test.json。工作台复制接管指令后，由外部智能体操作同一个项目和本地服务，用户不用手动搬运 JSON。API 自动运行尚未开放，仅有协议及禁用的设置项。没有真实研究、模型调用、远端推送或新的开发任务。

旧项目仍保留兼容引擎布局。命令边界暂停、定量高级操作走 CLI、手动接续等原有限制不变。未做任意阶段回滚、在线正文编辑或跨模式切换。
