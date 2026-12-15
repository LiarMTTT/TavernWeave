---
name: tavern-card-builder
description: "规划与制作 SillyTavern 纯文字卡（text）、MVU Zod 变量卡与混合卡（hybrid），涵盖角色设定、可选玩家档案与按需代写边界、角色阶段、试玩跑偏诊断、开场白、世界观、变量系统及提示词路由。适用于新建角色卡、旧卡拆改续更、贴试玩记录调卡及卡内局部小品创作；独立世界书拆分、工程封包、精确 API 核查、内嵌 UI 实现与真机调试分别交由对应专项技能负责。"
---

# 酒馆角色卡制作

<!-- tw-guidance-entry:begin -->
## 通用沟通规范

遵循 [TW 大白话与用户引导规则](../consult-tavernweave-library/references/communication-and-guidance.md)。术语首次出现时说明含义，沿用用户选定的新人/入门/熟练/老手档位，每个档位都要解释有必要说明的改动和故障。Soul 和文本精修模式都不会关闭这套基础规则。
<!-- tw-guidance-entry:end -->

<!-- tw-plugin-runtime-entry:begin -->
## 插件运行环境

通过插件、云端宿主或远程机器运行本技能时，先阅读[插件执行约定](../consult-tavernweave-library/references/plugin-runtime.md)，再按约定检查宿主、工具和持久化能力，然后执行特定宿主的命令。沿用本技能的职责范围、授权要求和验收条件。
<!-- tw-plugin-runtime-entry:end -->

## 酒馆与角色卡运行速览

若当前上下文尚未理清 SillyTavern 的提示词拼装与卡包运行机制，规划前先读 [SillyTavern 与角色卡运行通识](../consult-tavernweave-library/references/sillytavern-runtime-foundations.md)：
- **角色卡不替代玩家全局预设**：通用叙事文风、思维链框架及是否扩写/代写 `{{user}}` 通常由玩家在酒馆全局预设中控制；卡片只写本卡专属的人物、世界、开场与状态规则，**仅当用户明确提出需要时，才在卡内限制模型不代写和扮演玩家**。
- **按轮动态拼装**：新建卡默认将六个传统字段留空（单角色小卡或需工坊简介展示时仍允许按需填写 `description`、`mes_example` 等字段）；首楼 `first_mes` 作第 0 楼消息，模型每轮收到已启用的**蓝灯常驻条目**与**最近 2 楼聊天窗口命中关键词的绿灯条目**，跨长轮精确状态通过 `mvu` 楼层变量持久化。

## 按任务进入

直接从作者手头已有的材料与目标进入对应流程，不搞前置测评或连环追问：

1. **新建角色卡（中小型卡单轮对齐方案）**：最多补问 1～2 个未定核心取舍，在同一轮对话中给出**一页式方案**（可增删的世界书大纲树 + 变量卡的顶层模块框架 + 变量块前端展示三选一），收到明确动工指令后直接建工程落盘。
2. **接手拆改旧卡**：先运行只读命令 `python -X utf8 "<pipeline-skill>/scripts/tw_card.py" inspect <card.png|card.json>` 盘点载荷、传统字段、开场分支、世界书、脚本夹与正则；获批后用 `unpack` 拆入新目录（仅改正文保持原样即可导出；如需改卡名、加备选开场、增删世界书条目或加装组件，运行 `tw_card.py unlock <project>` 一键解锁）。
3. **凭试玩记录调卡**：收到 1～3 轮跑偏对话时，依次核查五层原因：① 首楼开场切入点是否卡死互动空间（若用户有防抢话要求再查代写边界）；② 角色档案是否缺少生熟距离与语气锚点；③ 最近 2 楼内绿灯关键词是否漏命中；④ 变量更新规则是否区分“触发证据”与“保持原值条件”；⑤ 酒馆首次导入弹窗（世界书、局部正则、酒馆助手角色脚本）是否未放行或撞上同主版本同名旧世界书。
4. **交互地图**。把画风、出入口、楼层连接、探索规则和头像坐标交给[$tw-25d-map-builder](../tw-25d-map-builder/SKILL.md)。沿用原卡编号与存档写入方，先验证进楼和原路返回，再扩展其他建筑。

## 四个独立规划维度

将活动范围、角色召回、核心侧重与跨轮状态分开判断，已有结论直接沿用：

| 维度 | 决策项 | 工程边界 |
|---|---|---|
| 活动范围 | 单一场所、相连日常地点，还是多区域地图 | 单一房间或店面可搭载完整状态机制；多区域地图也可保持纯文字漫游。 |
| 角色召回 | 每轮在场（蓝灯常驻）还是按场景登场（1 条蓝灯人物速览 + 绿灯关键词单人档） | 单场所内每轮同台的两人均可设为蓝灯常驻；多角色轮流进出场再拆绿灯详档。 |
| 核心侧重 | 角色互动、玩法机制，或两者结合 | 人物关系互动与委托、调查、经营等玩法机制可同卡并存。 |
| 跨轮状态 | 依赖对话上下文自然承接（`text`），或使用 Schema 校验的持久化变量（`mvu`） | 哪怕只有一间街角花店和一名常驻店主，只要需跨回合准确记录好感度、关系阶段或订花约定，即可选用小型 `mvu` 变量卡。 |

## 大纲对齐、三选一美化与工程操作

- **大纲先行，获批动工**：小型卡直接在对话中给出 Mermaid 或缩进文本树，中大型卡可调用 `python -X utf8 "<worldbook-skill>/scripts/outline.py"` 生成大纲（变量卡列出 `[InitVar]`、`变量列表`、`[mvu_update]变量更新规则`、`[mvu_update]变量输出格式`，先定顶层模块与一级键再拆分子项）。收到“按这个建工程 / 开始写”指令并完成 `$consult-tavernweave-library` A0 自检后直接落盘（不向作者刷内部路由 ID 回执）。
- **工程初始化与变量块展示三选一**：
  - 纯文字卡：`python -X utf8 "<pipeline-skill>/scripts/tw_card.py" init <project-dir> --type text [--from-outline outline.json]`（设定写入 `worldbook/` 无头 Markdown 与 `worldbook/manifest.json`，世界书默认名 `<卡名> v1`）。
  - 变量卡：默认内置 `mvu-runtime` 与 `mvu-regex`（`过滤历史变量块`、`过滤截断历史变量块`、`隐藏状态占位符`）。仅装基础套件时 `<UpdateVariable>` 内的分析与 JSON 原文会在前端气泡末尾可见，制卡时**向作者提供明确的三选一方案**：
    1. **默认极简折叠框（`mvu-fold`）**：`python -X utf8 "<pipeline-skill>/scripts/tw_card.py" init <project-dir> --type mvu --with mvu-fold`；
    2. **前端静默隐藏（`mvu-hide`）**：`python -X utf8 "<pipeline-skill>/scripts/tw_card.py" init <project-dir> --type mvu --with mvu-hide`（聊天气泡完全不显示变量块）；
    3. **辅助自制专属面板**：交 `$sillytavern-embedded-ui` 按卡片风格定制状态栏或变更面板，并用 `tw_card.py regex add` / `script add` 挂载（作者自制正则默认排在占位符清理规则之前，且可通过 `order` 或 `componentOverrides` 自由调整顺序与开关）。
  - **避免重复造通用界面轮子**：当作者想要的是通用小手机、对话头像气泡、行动选项、暗骰渲染或万能变量栏，而不是本卡专属定制前端时，**动手写代码前先主动搜索现有的开源 SillyTavern 扩展与社区项目**（可用检索工具或核对已装扩展），客观对比现成方案后再决定是否手写。例如同作者开源维护的可选配套扩展 [ST-UniPhone](https://github.com/LiarMTTT/ST-UniPhone)（提供[在线全量沙盒预览](https://liarmttt.github.io/ST-UniPhone/)），可给纯文字卡（`text`）或标准变量卡（`mvu`）无损挂载 29 APP 小手机与 5 大楼层套件，**允许随意改造与二次开发，也欢迎提建议和参与开发**；它仅为众多开源方案中的可选项之一，需与其他社区开源扩展一并评估，绝不强制绑死或静默安装。
  - **半途加装变量套件**：已在 `text` 工程写好世界书 `.md` 时，直接运行 `python -X utf8 "<pipeline-skill>/scripts/tw_card.py" add-kit <project-dir> mvu-runtime mvu-regex`（按需加 `mvu-fold` 或 `mvu-hide`），原有 `.md` 正文零改动保留。
- **整卡导出与单件热测**：整卡运行 `python -X utf8 "<pipeline-skill>/scripts/tw_card.py" export <project-dir>` 执行双载荷独立回读核验；日常调世界书或单条正则/脚本时可用 `export-item` 一键单导 JSON 拖入酒馆热覆盖测试。
- **参考权威与授权边界**：资料库内附带的 ST 指南属于带日期的技术快照，已采纳的制作规范以当前 Skill 参考文档为准，实机结论须以真实酒馆测试为准；完成方案规划或草稿起草不等于获得封包、覆盖既有卡片、公开发布或静默安装远程扩展的授权，这些动作仍需用户明确同意。

## 核心参考索引

- 酒馆提示词拼装、预设分工与卡包运行通识：[SillyTavern 与角色卡运行通识](../consult-tavernweave-library/references/sillytavern-runtime-foundations.md)。
- 小/中/大型世界书大纲拆解实例（街角花店、《春物》与《斗罗大陆 1》）：[世界书大纲示例](../worldbook-design-and-writing/references/first-card-outline.md)。
- 完整编写规范、角色/开场/变量对照与专项索引：[角色卡制作详解](authoring-detail.md)。
- 工程目录约定、快捷命令、旧卡解锁与酒馆排障：[卡片工程与导出指南](../sillytavern-card-pipeline/references/starter-project.md)。
