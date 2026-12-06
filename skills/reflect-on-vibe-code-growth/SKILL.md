---
name: reflect-on-vibe-code-growth
description: "Reassess a user's complete Vibe Code capability network from currently available host conversations, workspace, project-state, and delivery evidence; produce both a detailed standalone text assessment form and a seven-part interactive Vibe Code 成长历程 report; compare only genuinely comparable dimensions with prior immutable mirror records; and optionally save an append-only local history. Use when the user says 照镜子, 分析我的 Vibe Code 成长历程, 再次核验成长, 和上次履历比较, 保存照镜子履历, 从上一次履历继续分析, 只要文字评估, or 导出文字评估表单. Keep exact measurements, user reports, estimates, behavior-evidence scores, and unverifiable claims separate."
---

# 照镜子 · Vibe Code 能力网络评估与成长履历

<!-- tw-guidance-entry:begin -->
## Shared communication

Apply [TW plain-language and guidance rules](../consult-tavernweave-library/references/communication-and-guidance.md): explain terms on first use, keep the user-selected 新人/入门/熟练/老手 level, and still explain needed changes and bugs at every level. Soul and prose modes never disable this baseline.
<!-- tw-guidance-entry:end -->

<!-- tw-plugin-runtime-entry:begin -->
## Plugin runtime

When this Skill runs through a plugin, cloud host, or remote machine, read [the plugin execution contract](../consult-tavernweave-library/references/plugin-runtime.md) at entry and apply its host, tool, and persistence checks before host-specific commands. Keep this Skill's scope, authorization, and acceptance gates.
<!-- tw-plugin-runtime-entry:end -->

基于当前可访问的宿主会话、工作区、Git 状态与交付回执，对用户的完整 Vibe Code 能力网络做独立重评，并在用户明确要求保存时以仅追加（append-only）事务写入本地履历。过往履历仅作不可篡改的历史对照证据，不充当本次评分锚点、能力上限或固定分母。

## 1. 证据五分类与完整能力网络重评

读取已授权的材料并记录各来源的实际观测窗口与盲区（仅分析时不擅建本地履历；默认仅落盘脱敏摘要、指标与证据引用，严禁保存原始完整对话、密钥、Cookie 或把 `.private` 履历与个人数字写进公开 Skill 源码）。每条证据显式归入五类之一：
- `exact`（具名且同口径官方导出、文件、哈希或机器记录；缺统一导出时严禁用字符数折算 Token 或直接混加 Chat 与 Codex Token）；
- `user-reported`（用户自报，保留原始口径说明）；
- `phase-estimate`（阶段估算，注明假设与误差）；
- `behavioral-evidence-score`（基于行为证据的当期表现评分，不冒充精确测量）；
- `unverifiable`（现有材料无法核验）。

每次重评均从当前实据独立打分（不沿旧分加减续算），覆盖并去重区分至少 11 项维度：
1. 决断力；2. 纠错能力与反应速度；3. 学习速度与跨域迁移；4. 驾驶同步率与持续校准；5. 产品定义与架构；6. 验收证据与交付；7. Token 经济性；8. 项目组合与可持续性；
9. **深度思考能力**：社会议题、未来展望、现实观察反馈、项目结构与技术规划中的问题分层、因果链、反例推演与观点修正（区别于学习速度）；
10. **上游架构能力**：自研或吸收外部架构、提炼稳定约束、定义下游接口并将架构固化为项目权威或工作流（区别于一般系统理解）；
11. **创新能力**：改造既有工程、复用轮子优化升级、跨域组合并将参考素材转化为可验证的新结构或体验（不以新奇命名或开坑数量充数）。

允许增删或合并维度，逐项记录稳定 `dimensionId`、`confidence`、`scoringMethod`、证据引用与当期分数/未评分原因；项目达成度按“定义 / 实现 / 自动验证 / 构建封装 / 人工验收 / 发布回读”六道门分列，前置过门不冒充后置过门。

## 2. 历史链校验与同口径比较规则

读取旧节点前先校验本地履历链完整性（遇哈希不符、索引漂移、断链或映射缺失立即停报损坏，严禁静默重开新链）：

```bash
node <skill-root>/scripts/validate-mirror-record.mjs --root <照镜子履历根目录>
```

结构遵循 [mirror-record.schema.json](references/mirror-record.schema.json)：旧节点原样只读保留；`rubricVersion` 变更时须提供维度映射；仅当量表、定义与评分法一致且前后均有数值时才算 `delta`（同口径但任一端缺分记 `unscored` 显示“同维度，暂无可比数值”；合并/退役/改量表项标“量表变化，不直接比较”）。

## 3. 双形态同源报告与事务化落盘

默认同源输出两份结果（均由当前结构化记录驱动，严禁硬编码默认个人数据；缺省 `coreDimensionIds` 时共用决断力、纠错能力、学习速度、驾驶同步率四项核心 ID）：
1. **独立完整 Markdown 文字评估表单**：直接在回复正文连续输出（用户指定“只要文字评估 / 导出文字评估表单”时可运行 [render-text-assessment.mjs](scripts/render-text-assessment.mjs) 或同格式直出，免生画板），包含结论先行、证据边界、完整能力网、四项核心、Token 经济、项目六道门、成长历程、可比变化、下阶段建议与终判，每项主能力写全“当前判断 / 证据 / 限制 / 下一步”。
2. **七章交互式驾驶舱报告（[vibe-code-growth-report.html](assets/vibe-code-growth-report.html)）**：含精简总表、能力网络、四项核心、Token 经济、项目达成、历程、结论；保持紧凑驾驶舱布局（所有核心/能力簇/维度节点均为全区域可点击且支持键盘保留焦点的原生 `button`，重开页面覆盖重绘不重复追加，保留完整维度表、证据展开与导出文字评估入口）。

页面内导出按钮仅生成便携副本；正式写入本地履历必须调用独占锁事务脚本（先暂存校验并生成 `assessment.md` 计算三件套 SHA-256，再原子更新 `index.json` 与 `latest.json`；遇未完事务停步按[履历恢复说明](references/history-recovery.md)显式恢复，保存后重跑 `validate-mirror-record.mjs` 复核）：

```bash
node "<skill-root>/scripts/save-mirror-record.mjs" \
  --root "<照镜子履历根目录>" \
  --record "<当前评估草稿.json>" \
  --template "<skill-root>/assets/vibe-code-growth-report.html"
```

交付返回：观测窗口与缺口、完整能力网与四核心判断、六门达成度与 Token 经济、历史轨迹与可比变化、文字评估/交互报告/记录路径、自动验证与未执行门禁及下一条验收指令。
