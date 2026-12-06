# 整卡创作推进流程

## 目录

1. 前期盘点
2. 关键架构决策
3. 复杂工程的设计台账
4. 可选 CoT 归属与拼接
5. 端到端制作顺序
6. 专项技能交接

本流程用于推进完整角色卡的从零搭建或系统改造；单条开场白、单件道具或单人档案的起草请求直接走[基础字段与局部创作](card-writing.md)或[角色档案设计](character-design.md)，无需展开整套台账。

## 1. 前期盘点

- **从零做新卡**：先在对话中给出[可增删的世界书大纲](../../worldbook-design-and-writing/references/first-card-outline.md)，对齐开场处境、跨轮状态顶层框架与拟用界面；获批动工后先写世界书与角色档，变量卡再按“先确认顶层框架与顶层字段、后拆分子项”的顺序落盘。
- **接手既有材料**：修改前先做只读盘点（单张卡包运行 `tw_card.py inspect`），查清卡包规范版本、非空传统字段、开场分支、世界书、局部正则、酒馆助手脚本、变量指令方言与外部依赖，并保留原始文件作回退基准。

## 2. 关键架构决策

仅就改变工程结构或职责归属的分歧请作者确认：
- 运行时主类型（`text`、`mvu_zod` 或 `hybrid`）与能力标记（[角色卡类型与运行时依赖](card-types-and-runtime-dependencies.md)）；
- 活动范围规模（小型 / 中型 / 大型，见[规划与加载](../../worldbook-design-and-writing/references/planning-and-loading.md#1-scope-size-and-authority)）与单核心/多核心角色结构（[世界书整合与路由](lorebook-and-prompts.md)）；
- 固定多开场切换还是动态建卡开局（[开场策略](opening-strategies.md)）；
- 是否需要自定义 CoT 增量、内嵌界面、发布分级边界，以及可选的 `{{user}}` 代写限制（仅在用户明确提出需要时设置，见[玩家档案与演绎权限](player-profile-and-agency.md)）。

任何成卡均须具备可用开场白与实质世界书；维护旧卡时未经授权不清空仍在生效的传统字段。

## 3. 复杂工程的设计台账

按项目复杂度选用所需台账（小型纯文字卡通常只需 `card.json` 与 `worldbook/manifest.json`）：
1. **内容结构图** — 核心角色、可玩场所、公共规则、可选支线与开场分支。
2. **状态字段表** — 字段路径、Zod 类型、`[InitVar]` 初值依据、更新/保持条件与只读消费端。
3. **CoT 模块表** — 预设主阶段、本卡补充规则、条件模块与目标接收模型。
4. **运行依赖表** — 工程 `kits/` 固化套件、局部正则、助手脚本、宿主扩展与远程镜像回退。

若目标仓库维护了独立组件注册表，通过 `$sillytavern-card-components` 读取其声明契约，不在创作文档里手工复制注册项。

## 4. 可选 CoT 归属与拼接

自定义 CoT 独立于 MVU（见[自定义 CoT 设计与编写](cot-design-and-authoring.md)）：
- 跨卡通用的回合检查留在预设主 CoT；
- 本卡特有的知情核查与演出边界写成简短卡片增量或条件模块，分步模式下路由给剧情模型（`[mvu_plot]`）；
- 变量更新判定只发给更新模型（`[mvu_update]`），确定性数值换算交由脚本执行；
- 涉及注入深度、排序与宏求值细节时通过 `$sillytavern-api-reference` 核实目标版本行为。

## 5. 端到端制作顺序

1. 确认范围、主卡型、活动范围规模与写盘授权。
2. 初始化工程（`tw_card.py init`）或拆出工作副本（`tw_card.py unpack`）。
3. 编写世界书条目（[世界书设计与写作](../../worldbook-design-and-writing/SKILL.md)）与角色档案（[角色档案设计](character-design.md)），同步维护 `worldbook/manifest.json`。
4. 对 `mvu` 卡（含半途运行 `tw_card.py add-kit` 升级的工程），先对齐顶层状态模块与顶层字段，确认后再拆分子项并编写 `[InitVar]`、`scripts/schema.js`、更新/保持规则、`变量列表` 与 `state-cases.json`（[变量系统](variable-systems.md)）；询问作者选用默认折叠 `mvu-fold`、静默隐藏 `mvu-hide` 还是辅助自制样式；确需按状态切换人设表现时再补[角色阶段](character-stages.md)。
5. 编写 `greetings/*.md`（[开场策略](opening-strategies.md)），需要状态栏或内嵌界面时交由 `$sillytavern-embedded-ui` 按卡片风格定制。
6. 中文正文对照[自然中文审阅](../../rewrite-natural-prose/references/natural-chinese-review.md)精简，运行 `tw_card.py export` 完成双端回读核验；实聊出现偏差时按[演绎审查与纠偏](character-review-and-correction.md)定位修复。

## 6. 专项技能交接

跨技能交接时写明目标 Skill、输入路径、预期产出与验收条件，不将创作定稿等同于客户端安装或公开发布许可。
