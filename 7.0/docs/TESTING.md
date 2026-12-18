# 本轮离线工程验收 · 2026-12-18

独立完整回归 363 项，358 通过，4 项因私人原件缺失报错，1 项按原规则跳过。原 22 项中 18 项在独立环境通过，另 4 项使用本机哈希匹配的原件定向复测通过。控制 V006 使用隔离 TEST 契约，不替代真实科研记录。未变更科研逻辑。

先定向复测原失败项，最后一次完整执行 scripts/regress.py，未设置 PAPER_TEST_ARCHIVE。21 套结果见 regression.json，逐项见 control-results.md。旧框架出厂状态只在测试拷贝中构造。原断言和跳过调用的 AST 与上次提交一致。另设 PAPER_TEST_ARCHIVE 时只取四件原件，目录受限，原锁定哈希必须匹配。archive-recheck.json 为本轮仅复测四项的结果。原 V014 跳过项仍因缺少上一轮真实稿件而跳过。

服务 10 项通过。运行 node tests/handoff.cjs 18783 会自动在空闲且未使用的测试端口启动隔离服务，复测时请换新端口。Edge 创建项目并读取剪贴板，复用原 V16 合成冻结夹具和 test_logic_plan.make_outline。外部进程读取项目、提交细纲、执行原校验。浏览器自动显示阶段变化。重新载入后找回 writing/outline_check.json，下一阶段生成 draft_request，原细纲、请求和检查文件内容及修改时间不变。验证了 API 选项禁用、后端拒绝 API 设置。未生成正文，未调用科研模型。仅有本机回环通信。见 handoff-test.json。

## 2026-12-17 上轮记录（下方数字仅对应历史版本）

| 入口 | 证据和结果 |
|---|---|
| install.cmd / start.cmd | Python 3.12，pip check 无冲突，实际本机启动回环服务并自动打开浏览器。依赖快照见 environment.txt |
| 源码对照 | protection.json 记录 1695 项，旧树 Git 状态一致。1194 项原引擎迁移文件逐字节一致。原补丁 10 项里 5 项后像与 HEAD 相同。其余涉及新提示词拆分、匿名化和调用流程，当前入口显式传 candidate_generation=True，保留实际工作树，未回放补丁 |
| 根 CLI | socioweave.py validate validate 使用本库 Git 对象临时验证，validate.txt 为 true。demo.txt 内 80 项通过，与下方套件重叠，不重复相加 |
| 原版隔离回归 | regression.json 中 21 套，363 项，340 通过，16 报错，6 断言失败，1 跳过。原代码与断言未修改 |
| 另外提供历史测试档案 | archive-regression.json 复测控制 V002 至 V006 的 43 项，42 通过。V001 锁定的 137 项哈希全部一致。现场复核关闭时临时副本自动释放 |
| 新服务 | service-tests.txt 中 10 项通过，含 V16 合成上游、真实隔离 CLI、暂停、配置、文件访问、同名保护和合成 Stata 数据读取 |
| 浏览器 | Edge 无头模式在 1366×768、1440×900、1920×1080 遍历 18 个路由视图。创建、导入、重载、阅读、合成稿真实排版和 DOCX 下载通过，未观察到脚本和控制台错误或页面级横向溢出。见 browser.json 和 screens。没有对每个控件逐项人工验收 |

## 失败与限制

独立套件缺少控制 V001 历史文件、较早的期刊与分析清单、V006 的历史模型响应和原始页文本。可选对照仅从另一个本地档案读取，一次性放进测试临时目录。它没有改变独立验收数字。旧控制 V002 用例期望所有公共资源都未建设，与现存资源不符。另有文献 V004/V007/V008 各 1 项、定量 V002 共 3 项仍用旧 G5 材料，期望只有 1 条退回，现有学术校验还要求其他审查证据。V014 仅一项要求前次真实稿件而跳过。没有伪造证据、删除断言或降低门禁。详见 FEATURE_MATRIX.md。

## 复现

从项目根目录运行。脚本将原套件复制到临时目录，分进程隔离模块同名冲突。

    .\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
    .\.venv\Scripts\python.exe scripts/regress.py
    .\.venv\Scripts\python.exe scripts/regress.py 00v009 06v004 06v005 07v016
    .\.venv\Scripts\python.exe socioweave.py demo
    .\.venv\Scripts\python.exe socioweave.py validate validate

可选历史比对需在当前 PowerShell 进程设置 PAPER_TEST_ARCHIVE 指向持有第 1 版四份非公开锁定原件的本机档案根目录，再执行 scripts/regress.py 00v002 00v003 00v004 00v005 00v006。常规验收不要设置此变量。测试通过不代表科研效果通过。

浏览器复测需要本机 Edge、Node 和可解析的 playwright。先启动 server.py --test --port 18768，再在另一终端运行 node tests/browser.cjs 18768。请使用空闲新端口获得空白测试空间。测试脚本只向隔离端口提交合成资料，复用原 test_writing_b 夹具，截图会更新。正式 workspace 不参与测试。
