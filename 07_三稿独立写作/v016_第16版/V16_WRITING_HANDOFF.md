# V16 分节论证与问题递进接续记录

合并前分支为 topic-standards-restore-6.0c，HEAD 为 d51940c。工作树含六处未提交的写作连贯性修改及本地恢复补丁。两轮补丁正反向检查均显示上下文差异。基于第一轮快照依次复现两轮代码增量，再以目标代码和完整开发副本核对并合并。既有写作连贯性要求与结构库一并保留，作为本次提交的依赖。

第一轮加入 composition_note 和 argument_units，保留旧 paragraphs/task 的读取与必要校验，交由写作者安排段落。第二轮让问题的展开先于材料排列，按论证组织多个来源，通过叙述延续、经验对照和解释修正衔接自然段。正文请求保留论证内容、来源和既有细纲选择，移除编辑私注。

修改文件包括 outline_b.py、draft_b.py、language_library.json、test_writing_b.py 和模块说明，另纳入已在工作树中的 structure_library.json，追加本记录和 V16 更新日志。生产入口仍由 pipeline_b.py 调用。动态结构选项、既有资源哈希登记和细纲冻结校验均沿用。

目标树通过 V16 9 项和核心 demo 73 项。参考树的 15/79 另含文献书目格式、作者拼写、旧任务投影和篇幅警告等测试。对应的参考树书目投影、篇幅默认值、CLI 默认值和其他独立改动留在参考树。合并前后的同一定量夹具生成的两份请求逐字段一致。既有定性细纲、新旧混用和新格式校验均通过。凤翔回放以原有请求为对照，通过实际 CLI 保存并渲染八章、20 节、42 个论证单元，composition_note、purpose、development 和 sources 在正文请求中保持原值。

后续真实试跑可在新的写作工作目录从 python -B socioweave.py write start <冻结选题运行ID> 开始。已有冻结写作材料可通过 write outline-request --work-dir <目录> 续接，再用 write save-outline 和 write draft-request 交接。此次回放使用临时目录，原试跑材料保留。
