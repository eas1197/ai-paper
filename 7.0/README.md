# AI-Paper 7.0 · 本地科研工作台

本地开发预览版。原有科研引擎保留在 core/engine。入口和迁移状态见 [功能继承清单](docs/FEATURE_MATRIX.md)，交付边界见 [当前状态](docs/STATUS.md)。

## Windows 启动

本机已配置独立 Python 3.12 虚拟环境，双击 start.cmd，浏览器打开 http://127.0.0.1:8765/ 。保持窗口运行，结束后在窗口按 Ctrl+C。若端口占用，关闭上次启动的服务，或执行 .venv\Scripts\python.exe server.py --port 8766 --open。请勿同时启动多个服务操作同一项目。

新机器先安装 Python 3.12 和 Git，保留完整本地仓库历史，双击 install.cmd 安装 requirements.txt，再运行 start.cmd。安装需要网络。应用静态资源全部本地加载。模型任务依赖旧版支持的 Codex CLI 登录环境或外部文件交接，打开工作台本身无需密钥。未连接模型时可查阅、导入和导出已有合格成果。不要把服务转发到公网。

## 使用

1. 新建项目。选题与写作使用原选题漏斗，联网自主选题或本地给定主题。联网 3 选 1、本地 2 选 1，允许无胜者。选题确认转入正式 3＋30。实验与正式选项控制写作。默认篇幅取 V16 的 18000。不要把本地选题理解为断网，背景核查和模型调用可能向外发送资料。
2. 本地选题导入 DOCX、MD、TXT、CSV。仅归档文件请与研究材料分开。涉及隐私先脱敏并确认授权。应用会在执行前提示。定量入口可编制清单、逐份读取 DTA、SAV、ZSAV、CSV 元数据。分析协议、主模型及旧式运行走原 CLI。
3. 打开项目查看阶段、文件、日志和下一步。一次只运行一个命令，暂停在命令结束时生效。项目概览点击“复制接管指令”，连同任务粘贴给 Codex 或 Antigravity。智能体通过同一个本地服务读取检查点并提交结果，用户无需手动传递 JSON。独立评阅和模型返回由对应人员或外部智能体完成。准备评阅材料后可在文献页取得任务。导入 review_report.json、external_batch.json、outline_response.json、draft_response.json、voice_response.json 后按可用操作提交。下一版用 review_report-2.json 等，文件名不覆盖。原引擎会验证凭证及响应。已提交响应不会自动反复提交。
4. 细纲、正文及统修合格后按原版式导出 Word。写作命令执行前保留 writing 历史。重新生成请求后需核验下游证据。项目根目录 workspace 保存全部本地工作，请自行保护和备份。禁止把未经信任的外部项目当作可执行引擎导入。

## 诊断与开发

在项目根目录执行以下 PowerShell 命令。旧 CLI 若要访问指定项目，请先查看项目 ID。用绝对路径向旧 CLI 传递输入文件。

    .\.venv\Scripts\python.exe server.py --state
    .\.venv\Scripts\python.exe socioweave.py --help
    .\.venv\Scripts\python.exe socioweave.py validate validate
    .\.venv\Scripts\python.exe socioweave.py quant capabilities
    .\.venv\Scripts\python.exe socioweave.py --project <ID> quant --help

[架构和接口](docs/ARCHITECTURE.md) · [开发](docs/DEVELOPMENT.md) · [测试](docs/TESTING.md) · [决策](docs/DECISIONS.md) · [评判构想](13_评判/版本索引.md)
