# SillyTavern 与角色卡运行通识

面向统筹规划角色卡、世界书与状态系统的模型与作者，用一页说明 SillyTavern（酒馆）的完整运行链路。若当前上下文已涵盖相关机制，无需重复通读；纯文字卡只需看前两节即可完成规划。

## 1. 四层职责分工：预设、角色卡、世界书与扩展

SillyTavern 本身不是大模型，而是在本地管理会话、按规则筛选并拼装提示词（Prompt）、调用模型接口并渲染回复的宿主前端。单轮对话由四个彼此独立的层级配合完成：

| 层级 | 核心职责 | 制卡规划边界（防越界冲突） |
| --- | --- | --- |
| **玩家全局预设（Preset）** | 控制跨卡通用的系统指令、叙事文风、思维链（CoT）框架、生成采样参数，以及是否允许扩写或代写 `{{user}}` | **角色卡不要越俎代庖充当预设**：不在卡内塞通用破限、长篇文风说教，除非用户明确提出需要，否则也不默认写入“禁止代写/扮演玩家”规则，以免与玩家自用预设打架 |
| **角色卡容器（PNG / JSON）** | 随单张卡发布的便携包：含首楼开场白、内嵌绑定世界书，以及可选的局部正则与酒馆助手脚本 | 新建卡默认将 `description`、`personality`、`scenario`、`mes_example`、`system_prompt`、`post_history_instructions` 六个传统字段留空（传统字段每轮无条件挤占上下文且无法按场景开关），把人物、世界与本卡专属规则统一收归世界书 |
| **世界书（World Info / Lorebook）** | 按“蓝灯常驻”或“绿灯关键词匹配”动态筛选本轮所需设定，按指定位置拼入当轮请求 | **模型看不到整本世界书文件**：只有本轮被激活并拼进请求的条目对模型可见；文件存在或条目 `enabled: true` 均不代表本轮一定命中 |
| **局部正则与酒馆助手脚本** | 局部正则按阶段转换气泡显示或送模文本；酒馆助手（Tavern Helper）脚本在浏览器 iframe 内运行 MVU 状态校验或挂载状态栏 | 脚本与局部正则随卡打包后，仍需玩家首次导入并打开角色时在酒馆弹窗中点确认放行才会实际运行；`text` 纯文字卡无需挂载任何角色脚本 |

## 2. 一轮纯文字对话是怎么跑起来的（`text` 卡基线）

模型本身没有跨轮硬盘，只根据**当轮实际收到的单次组装请求**生成回复：

1. **首楼就位（第 0 楼）**：打开新聊天时，酒馆将 `first_mes`（或玩家左右切换选中的 `alternate_greetings` 备选开场）作为第 0 楼真实助手消息放入历史，既展示给玩家，也进入后续上下文。
2. **扫描激活世界书**：玩家发出本轮消息后，酒馆收集所有**已启用的蓝灯常驻条目**（`constant: true`，免关键词匹配常驻入选，最终送达仍受宿主开关与上下文上限约束，适合放公共通则、常驻主角档案或群像人物速览），并扫描聊天窗口最近 `scan_depth` 条消息（新建卡默认 `scan_depth: 2`，且双向关闭原生递归以防词条连锁雪崩），将命中 `keys` 关键词的**绿灯条目**一并挑出。蓝灯人物速览/总纲与绿灯单人详档之间保留基础身份与关系摘要重叠属于正常兜底设计；在现代上下文窗口下常规蓝灯远未触及酒馆 `world_info_budget` 上限，日常制卡只需按职责切分条目并保持行文简明，无需测算或汇报 Token 预算。
3. **按位置与 `@D` 深度拼装请求**：常规人物与场景条目通常放在角色定义前后作为背景；需贴近当前回合末尾的即时状态投影与输出格式说明，使用按聊天消息倒数计数的深度位置注入（`@D2 -> @D1 -> @D0`，数字越小插入位置越靠近最新消息末尾）。
4. **模型生成与双轨渲染**：模型返回文本后，若配有角色局部正则，`markdownOnly` 规则仅美化玩家屏幕上的气泡外观（如把状态尾标渲染成徽章，不污染历史原文），`promptOnly` 规则仅裁剪以后轮次发给模型的上下文（如隐藏旧楼层的冗长更新块）。
5. **进入下一轮**：随着楼层增长，超出上下文预算的早期对话会滑出窗口。若仅靠对话余韵推进日常互动，`text` 纯文字卡即已完备；实际运行观测与请求核对可按 [E07 隔离检查与观察记录](../../sillytavern-runtime-debug/references/worldbook-isolated-runtime-checks.md)留存（未抓包核对时标为“运行待验证”）。

## 3. 按需叠加进阶机制：模板、MVU 变量与内嵌界面

仅当纯文字与原生关键词不足以支撑玩法时，才按需引入以下扩展能力（整卡类型 [text / mvu_zod / hybrid](../../tavern-card-builder/references/card-types-and-runtime-dependencies.md) 与世界书原生/模板加载属于两个独立维度）：

- **MVU 结构化跨轮状态（`mvu` 卡）**：解决“长对话滑窗后忘记数值、持有物、剧情进度或关系阶段”的问题。标准闭环由四条世界书条目加校验脚本组成：① 默认关闭的 `[InitVar]` 在首楼建立初始 `stat_data`；② `@D2 变量列表` 每轮将当前状态投射给模型；③ 模型在回复末尾按 `@D1 [mvu_update]变量更新规则` 与 `@D0 [mvu_update]变量输出格式` 提出 `<UpdateVariable><JSONPatch>` 更新补丁；④ 酒馆助手加载 `mvu-runtime` 与 `scripts/schema.js`（Zod 校验）解析并写回当前消息楼层，`mvu-regex` 过滤历史补丁（前端展示可配 `mvu-fold` 折叠框、`mvu-hide` 静默隐藏或自制状态栏），下一轮请求与自定义只读状态栏再从最新楼层读取。细则见[变量系统](../../tavern-card-builder/references/variable-systems.md)与[状态消费完备性约定](../../sillytavern-database-rolecards/references/worldbook-target-state-contract.md)。
- **提示词模板（ST-Prompt-Template / EJS）**：在已核实的求值入口**纯只读**读取 `stat_data` 变量状态并按条件投放条目（状态变化由 MVU 变量更新负责，严禁用 EJS 扫描聊天正文猜状态）；精确入口与版本行为由 [E03 版本核验](../../sillytavern-api-reference/references/worldbook-version-verification.md)查证。
- **内嵌界面（Embedded UI）**：状态栏、消息内容页（书信/论坛）或开场向导页运行在受限容器或 iframe 中。界面上的标签切换仅改本地视图；若按钮需要写变量或代发真实聊天消息，必须显式接回酒馆数据链，实现规范见 [embedded-ui](../../sillytavern-embedded-ui/SKILL.md)。

## 4. 重生成、切换候选页（Swipe）、编辑与回退边界

同一楼层可生成多条候选回复（swipe），玩家也可能重生成、编辑历史消息或回退分支。涉及跨轮状态的卡片需核清：状态绑定在单条消息楼层（MVU 默认随楼层存储，切换或删楼自然跟随当前有效分支）还是聊天全局作用域，避免旧补丁重复累加或界面与下一轮请求脱节。

## 5. 馆藏指南与专项技能导航

底层细节按需查阅随包馆藏（带版本日期边界，不替代真机实测）：[A2《角色卡格式规范》](st-guides/A2_角色卡格式规范.md)解释卡包容器；[A3《世界书优化》](st-guides/A3_世界书优化.md)解释激活与位置预算；[A4《提示词与预设》](st-guides/A4_提示词与预设.md)解释请求拼装；[A5《渲染管线与宏》](st-guides/A5_渲染管线与宏.md)区分显示态与提示词态；[B1《变量更新规则》](st-guides/B1_变量更新规则.md)解释状态更新链路。

精确签名查 [api-reference](../../sillytavern-api-reference/SKILL.md)；多表数据与迁移归 [database-rolecards](../../sillytavern-database-rolecards/SKILL.md)；正则阶段追踪归 [render-regex-pipeline](../../sillytavern-render-regex-pipeline/SKILL.md)；上下文去重与预算测量归 [performance](../../sillytavern-rolecard-performance/references/worldbook-output-budget.md)；真实酒馆导入与排障归 [runtime-debug](../../sillytavern-runtime-debug/SKILL.md)。
