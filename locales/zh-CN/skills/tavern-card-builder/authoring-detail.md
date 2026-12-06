# 角色卡制作详解与参考索引

确认角色卡范围后可按本页流程推进创作，或按具体问题直接查阅下方专项参考。

## 1. 新卡基线约定与工程结构

- **成卡必备要素**：任何可玩整卡（`text`、`mvu_zod` 或 `hybrid`）均须具备至少一条可用开场白（纯文本、开场界面或两者结合）与一本含实质内容的世界书。
- **传统六字段默认留空**：新建工程默认将 `description`、`personality`、`scenario`、`mes_example`、`system_prompt`、`post_history_instructions` 留空，角色、世界与规则统一写入 `worldbook/<分组>/*.md` 并由 `worldbook/manifest.json` 管理配置；接手旧卡时保留原卡仍在生效的传统字段，未经授权不清空迁移。
- **核心角色激活策略**：单核心角色档案使用蓝灯常驻；多核心角色使用“1 条蓝灯人物速览 + 各自绿灯关键词详档”（`scan_depth = 2`，双向关闭原生递归）。
- **套件入项固化**：必备运行套件（`mvu-runtime`、`mvu-regex`）与可选前端展示套件（`mvu-fold` 或 `mvu-hide`）直接拷入工程 `kits/` 目录并锁定文件 SHA-256，换机离线也能原样复现导出。

## 2. 推荐创作顺序

1. **先写世界书设定与角色档**：先落定公共场景、角色档案与核心规则，待实际互动场景清楚后再收敛变量字段，避免一开始空想冗余数值。
2. **再配变量契约（仅 `mvu` 卡）**：遵循“先定顶层框架与顶层字段、确认后再拆分子项”的顺序，配齐默认关闭的 `[InitVar]`（唯一初值源）、`变量列表`（`@D2`）、`[mvu_update]变量更新规则`（`@D1`）、`[mvu_update]变量输出格式`（`@D0`）与 `scripts/schema.js`（仅声明结构与边界，不通过 `.default(...)` 另写业务初值），并确认选用 `mvu-fold` 默认折叠、`mvu-hide` 静默隐藏或自制样式。
3. **编写开场白与定制状态栏**：在 `greetings/*.md` 中写出完整情境引入与自然参与切口（仅在用户明确提出需要时才附加限制代写玩家的规则）；如需状态栏或控制面板，交由 `$sillytavern-embedded-ui` 针对本卡状态路径独立定制。
4. **导出核验与真机试聊**：运行 `tw_card.py export` 完成 JSON/PNG 双端回读及 Zod、正则静态校验；随后导入真实 SillyTavern 检验弹窗放行与多轮对话表现。

## 3. 按需查阅专项参考

### 角色塑造与演绎诊断
- [character-design.md](references/character-design.md) — 稳定身份、日常支点、生熟距离、原声语料与正反写法对照。
- [player-profile-and-agency.md](references/player-profile-and-agency.md) — `{{user}}` 虚构设定、按需指定的代写边界，以及玩家动作意图与角色独立反应的区分。
- [character-stages.md](references/character-stages.md) — 按状态切换角色态度与表现的条件表及缺值回退。
- [character-review-and-correction.md](references/character-review-and-correction.md) — 改人设前先排查提示词投递、预设文风与原文歧义。
- [material-provenance.md](references/material-provenance.md) — 原作正典、同人二创与考据来源标注。

### 世界观、开场与变量系统
- [worldbuilding-design.md](references/worldbuilding-design.md) — 整卡世界范围划定，以及世界、状态与开场的一致性衔接。
- [world-mechanics-and-scenarios.md](references/world-mechanics-and-scenarios.md) — 有向篇章定幕、分歧留痕与变量驱动 EJS 的单向职责边界。
- [lorebook-and-prompts.md](references/lorebook-and-prompts.md) — 核心角色蓝绿灯基线、`[mvu_plot]` / `[mvu_update]` 接收方路由与条件式 CoT 拼接。
- [opening-strategies.md](references/opening-strategies.md) — 固定开场白写法对照、多开场初值同步、动态开局与自定义开场页。
- [card-writing.md](references/card-writing.md) — 传统字段界面映射、卡内单件小品创作与如实撰写发布简介。
- [variable-systems.md](references/variable-systems.md) — 必要状态筛选、标准四件套深度梯度、更新/保持规则对照与状态栏读取。
- [cot-design-and-authoring.md](references/cot-design-and-authoring.md) — 卡片专用 CoT 增量设计与模型/脚本职责切分。
- [memory-architecture.md](references/memory-architecture.md) — 世界书、MVU 状态、聊天历史与摘要各自承担的记忆层次。

### 旧卡维护、依赖盘点与验收
- [card-types-and-runtime-dependencies.md](references/card-types-and-runtime-dependencies.md) — `text` / `mvu_zod` / `hybrid` 判据与六类运行时依赖分类。
- [retrofit-and-text-cards.md](references/retrofit-and-text-cards.md) — 旧卡续更、二创边界、纯文本状态块与最小化 MVU 改造。
- [regex-and-runtime-requirements.md](references/regex-and-runtime-requirements.md) — 正则阶段幂等、脚本生命周期与外部 API 约束。
- [creative-authority.md](references/creative-authority.md) — 已确认、提议中、待定与已否决创作决策的维护方式。
- [validation.md](references/validation.md) — 静态链路核对、成品检查、真实酒馆验收与交接报告。

## 4. 跨技能协作边界

| 任务类型 | 负责技能 |
|---|---|
| 独立世界书拆分、加载选型与正文语义核对 | `$worldbook-design-and-writing` |
| 小说、设定集与网页资料抽取建库 | `$build-work-library` |
| SillyTavern / 酒馆助手 / 模板扩展精确接口查证 | `$sillytavern-api-reference` |
| 自定义状态栏、控制面板与消息内容页实现 | `$sillytavern-embedded-ui` |
| 正则渲染阶段追踪与方言核验 | `$sillytavern-render-regex-pipeline` |
| `tw_card.py` 工程操作、封包回读与发布门禁 | `$sillytavern-card-pipeline` |
| 真实 SillyTavern 实例复现、抓包与调试 | `$sillytavern-runtime-debug` |
| 现成段落去八股与自然中文润色 | `$rewrite-natural-prose` |
