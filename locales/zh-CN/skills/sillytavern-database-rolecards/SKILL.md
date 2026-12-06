---
name: sillytavern-database-rolecards
description: "设计并校验 SillyTavern 角色卡内的结构化多表数据模型，涵盖表结构定义、稳定主键、MVU 消息楼层存储、字段读写归属、幂等迁移设计，以及状态栏或控制中心等消费端核验。适用于具备小型数据库特征、需在常规多楼层对话中跨轮维护多表数据的角色卡。不引入外部 SQL 服务，也不在缺乏真实宿主证据时宣称支持同层数据库方案。"
---

# SillyTavern 卡内结构化数据模型

若任务是将原作小说、网页或图像考据整理为外部二创参考库并导出 Markdown、JSONL 或 SQLite，改用 `$build-work-library`；本技能专管角色卡内部的 MVU / 消息楼层结构化多表模型及其消费方。

<!-- tw-guidance-entry:begin -->
## 通用沟通规则

遵循 [TW 大白话与用户引导规则](../consult-tavernweave-library/references/communication-and-guidance.md)：术语首次出现时说明含义，沿用用户选定的新人/入门/熟练/老手挡位，各挡位均需讲清必要改动与故障。Soul 与文本精修模式不会关闭此基线。
<!-- tw-guidance-entry:end -->

<!-- tw-plugin-runtime-entry:begin -->
## 插件运行环境

通过插件、云端宿主或远程机器运行本技能时，先阅读[插件执行约定](../consult-tavernweave-library/references/plugin-runtime.md)，执行宿主特定命令前先核查宿主、工具与持久化能力，保持本技能的职责、授权与验收边界。
<!-- tw-plugin-runtime-entry:end -->

坚持单源维护：直接以卡片工程内的 `scripts/schema.js`（真实 Zod）、`[InitVar]` 与 `state-cases.json` 作为唯一数据契约，不要求作者额外双写酒馆根本不读取的私有 `model.json` 或 `bindings.json` 台账。

## 1. 存储路线与接口核实

当前正式支持基于消息楼层 `stat_data` 的常规多楼层（`multi-floor`）状态模型；实验性同层方案统一标为 `DBR-C8-UNVERIFIED`，不添加静默篡改存储作用域的回退逻辑。

- 定义多表主键、动态字典（`z.record`）与旧档迁移前阅读[角色卡数据模型规范](references/rolecard-data-model.md)；连接脚本、提示词、状态栏或控制中心前阅读[楼层与界面绑定契约](references/floor-and-ui-binding.md)。
- 世界书条目消费状态时，按[目标与状态完备性约定](references/worldbook-target-state-contract.md)追踪稳定目标键与初始化缺值兜底，不另起第二套 Schema。
- 调用 `getVariables`、`updateVariablesWith`、`Mvu.getMvuData` 及生命周期事件前，按需用 `$sillytavern-api-reference` 核对签名，优先做叶子路径增量更新与事件驱动刷新，避免整包覆盖替换。

## 2. 单源 Zod 建模、幂等迁移与读写归属

1. **单源 Zod 结构与状态用例**：遵循共享[变量系统约定](../tavern-card-builder/references/variable-systems.md)，先对齐顶层模块框架再拆分子表字段；哪怕 `[InitVar]` 初值为空 `{}` 或 `[]`，也在 `scripts/schema.js` 中写全完整的子项类型与枚举，并在 `state-cases.json` 覆盖初始态、边界态与根级 `.refine(...)` 跨表约束。
2. **确定性幂等迁移**：升级既有卡片表结构时，迁移函数须满足连续执行两次结果一致（幂等）并完整保留未知扩展字段；涉及删字段等有损变更须先获作者明确确认。
3. **单一写入归属**：每个字段路径在同一阶段只设唯一写入方（MVU 补丁更新或确定性助手脚本二选一），世界书 EJS 与状态栏全程保持纯只读消费。界面实现转交 `$sillytavern-embedded-ui`，整卡封包转交 `$sillytavern-card-pipeline`。

## 3. 真机待验边界与参考资料

离线 Zod 校验无法替代新开聊天初始化、消息编辑、切换候选回复（swipe）、切换聊天或重载后的宿主实测表现，交付时如实区分静态检查结果与待测酒馆项。

- [角色卡数据模型规范](references/rolecard-data-model.md)：多表主键、动态记录与幂等迁移模式。
- [楼层与界面绑定契约](references/floor-and-ui-binding.md)：MVU 楼层存储与界面刷新生命周期。
- [目标与状态完备性约定](references/worldbook-target-state-contract.md)：世界书只读消费完备性规则。
