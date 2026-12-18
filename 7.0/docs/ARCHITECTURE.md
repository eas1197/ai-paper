# 架构与接口

浏览器 frontend/index.html、styles.css、app.js 通过同源 HTTP 访问 server.py。backend/engine.py 把项目配置和已存在的检查点转换为允许的参数数组，执行项目自己的 socioweave.py 或 stage06.py。core/engine 包含科研源码、原提供方、资源、注册表及其测试。工作台、CLI、Codex、Gemini 可以共用服务，不向客户端发放模型凭证。产品没有独立重写研究逻辑。

workspace/<id>/project.json 是项目身份及用户选择。materials 保存输入，engine 是首次运行复制的私有兼容引擎，V009 在 runs_funnel/study 与 runs_candidate 下保存凭证。writing、history、run.log 分别对应写作、历史和日志。系统设置只影响新项目。统计沿用 call_usage.totals，按 thread_id 去重，缓存计入输入，缺失用量不作零估算。进程级串行保护限单服务。应用停止前等当前步骤结束，重启后读落盘状态。

| HTTP | 请求与返回 |
|---|---|
| GET /api/state | defaults、settings、providers、workspace、projects。项目包含 id、status、stage、details.phases、usage（在 details 中）、files、actions、log |
| POST /api/create | name、config，返回 id |
| POST /api/settings | 默认值对象，忽略非白名单字段 |
| POST /api/open | id，更新最近使用时间 |
| POST /api/upload?id=…&path=… | 原始二进制，单文件最多 100 MiB，拒绝穿越和同名覆盖 |
| GET /api/file?id=…&path=… | UTF-8 预览，download=1 下载原件 |
| POST /api/run | id、action，只接受当前 actions，异步执行，刷新 state 查看结果 |
| POST /api/pause | id，当前命令结束后停止，保留检查点 |

POST 除上传外使用 JSON，要求 X-Paper 请求头为 7。错误返回 HTTP 400 和 error。仅监听回环地址，不提供多用户隔离。外部智能体优先使用同一正在运行的 HTTP 服务。服务关闭后可用 server.py --state 和 --run ID ACTION。根 socioweave.py 为兼容命令，默认 workspace/cli，--project ID 可指定项目。绕过服务的旧命令不会写产品进程状态，不能和服务并发运行。完整参数见相应 --help。

评判只有前端规划及 13_评判、研究构想 两处资料。后续若实现须单独定义输入证据、输出和可选调用，不得改变现有主流程。

## 外部智能体接管

新项目默认 execution_mode=external。项目概览点击“复制接管指令”，把指令和任务交给 Codex 或 Antigravity。保持工作台运行，智能体用同机回环服务的 GET /api/project?id=项目ID 读取单个项目，核对 directory、config、details.checkpoint、files 和 actions。已运行的旧服务需重启以加载更新。不要开第二个服务并发写同一目录。

由智能体把阶段文件原字节交给已有 /api/upload，再按返回的 actions 执行 /api/run。响应和动作分别为 review_report → review、external_batch → external_batch、outline_response → save_outline、draft_response → save_draft、voice_response → voice_apply。文件以 .json 结尾，可加 -2 等版本号。每步等待退出并检查阶段报告，不能只看 HTTP 200。旧 CLI 依然可以按项目运行，直接写入的阶段文件由工作台读取，前端通常每五秒刷新，输入或阅读期间推迟至退出当前操作。需要完整任务状态和日志时优先走同一运行服务。人工只传递任务指令，无需中转成果文件。

## 后续 API 接入

backend/provider.py 仅定义 ModelProvider 协议。未来由实现方将同一引擎已生成的请求、输入哈希、项目和阶段标识、模型参数及预算送入提供方。输出绑定输入哈希、调用 ID、原始响应及实际用量，未知用量保持未知。结果仍由现有阶段入口核验。异常以 ProviderError 分类，保留最近有效检查点，不切换模型或执行方式。当前无实现、无 SDK、无密钥存储，配置页所有 API 字段停用，服务端拒绝 api 模式。
