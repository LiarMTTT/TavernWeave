---
name: worldbook-design-and-writing
description: "规划、拆分、合并、审阅与编写 SillyTavern 世界书：围绕具体场景决策需求，统筹设计蓝绿灯原生加载、模板条件输出、条目正文、例外条款、角色知情边界与配套配置。适用于独立世界书构建、保持原意的条目精修及原生/模板/局部混用选型；整卡角色设定、精确 API 核查、状态写入、真机调试与打包分归对应专项技能。"
---

# 世界书设计与写作

<!-- tw-guidance-entry:begin -->
## 通用沟通规则

遵循 [TW 大白话与引导规则](../consult-tavernweave-library/references/communication-and-guidance.md)。术语首次出现时要解释，沿用用户选定的新人/入门/熟练/老手挡位，并在每个挡位都讲清必要的改动和故障。Soul 和文本精修模式都不会关闭这些基本规则。
<!-- tw-guidance-entry:end -->

<!-- tw-plugin-runtime-entry:begin -->
## 插件运行环境

通过插件、云端宿主或远程机器运行本技能时，先阅读[插件执行约定](../consult-tavernweave-library/references/plugin-runtime.md)，并在执行特定宿主的命令前，完成其中要求的宿主、工具和持久化检查。继续遵守本技能的范围、授权和验收要求。
<!-- tw-plugin-runtime-entry:end -->

根据当前场景下模型需要做出的判断来组织条目，再用最简单的加载机制把必要信息稳定送入对应请求。遵循“一条负责一档”，标题直指单一对象（非确有必要不拼接 `xx与xx`）；避免按字数机械切分设定集，不在原生激活够用时提前引入模板控制器，**常规规划与编写过程主动不测算、不追问或汇报 Token 预算**。

## 按任务进入

- **规划新卡世界书大纲**：在对话中先给[第一份可编辑大纲](references/first-card-outline.md)。变量卡先列固定四件套（`[InitVar]` 默认关闭，`变量列表`、`[mvu_update]变量更新规则`、`[mvu_update]变量输出格式` 常驻开启），再列角色、世界与可选剧情，并附注首楼开场、需跨回合记录的状态与拟用界面。中大型卡运行 `python "<skill-root>/scripts/outline.py"` 输出 Mermaid 或缩进文本树（无终端时手写同结构树）。认可大纲仅代表结构对齐，收到明确动工指令后再创建工程文件。
- **起草或改写条目正文**：按[写作约定](references/writing-contracts.md)采用简明、客观、自然的现代标准语言，去冗余修饰、套话与句尾拔高（非角色语料或作者指定风格不用方言与古风文言腔），完整保留适用对象、模态力度、有效否定、角色知情边界与模板语法。单纯改写文字无需重问世界规模或打包整卡。
- **切分条目与配置加载**：按[规划与加载](references/planning-and-loading.md)选择激活方式。仅在新建或重构时确认小型 / 中型 / 大型范围；有效关键词扫描深度保持 `scan_depth = 2`（独立于 `@D` 提示词注入深度），双向关闭原生递归。
- **审阅既有世界书**：保持只读，区分源码已证实的问题、尚未提供的材料与待真机确认的运行表现，不把新卡默认结构强套到旧卡上。
- **对比措辞或位置敏感度**：按需选用[行为验证](references/behavioral-validation.md)与[研究来源](references/research-sources.md)设计受控对照，不作为日常条目的强制检查，也不擅自发起模型调用。

写文件前先经 `$consult-tavernweave-library` 读取 A0 与对应指南；需核对条目匹配、模板求值与请求组装顺序时，查阅 [SillyTavern 运行基础](../consult-tavernweave-library/references/sillytavern-runtime-foundations.md)。

## 工作流

1. **区分目标与候选手段**：把硬性要求（如“各势力必须拆成独立条目”）与待比较的实现偏好（如“是不是全改成 EJS 更好”）分开，环境支持度由技术核验确认。
2. **按单一职责切分并区分总分重叠**：每条负责一档，同一次判断必须同时看到的常规规则与高频例外放在同条内。平级同层条目之间内容不重复；但**蓝灯常驻的“人物速览 / 世界总纲”与绿灯详档之间须保留基础设定摘要重叠**，确保绿灯未触发时模型仍有底盘认知、绿灯触发时详档自身完整。
3. **优先采用原生加载**：每轮必用的公共底盘用蓝灯常驻，有明确专名的角色、分场景和支线用绿灯关键词；仅当加载结果取决于变量状态且原生并列短句不够用时，再引入条目内条件输出或显式读取控制器。
4. **正文与配置成对维护**：新建工程将无头纯 Markdown 存于 `worldbook/<分组>/*.md`，参数集中存于 `worldbook/manifest.json`；修改旧卡时保留原有条目 ID、`order` 与未知扩展字段。
5. **分层记录验证结果**：分开报告静态检查、导入导出往返、真实请求抓包、模型回合表现与作者确认。具体对照案例见[实例集](references/examples.md)。

## 职责边界

| 事项 | 负责技能与参考 |
|---|---|
| 整卡结构统筹、开场白、角色档案与成卡交付 | [tavern-card-builder](../tavern-card-builder/SKILL.md) |
| 原作/二创考据抽取与出处管理 | [build-work-library](../build-work-library/SKILL.md) |
| 守住语义边界的自然中文润色 | [rewrite-natural-prose](../rewrite-natural-prose/SKILL.md) |
| SillyTavern 与模板扩展版本核验、禁用条目读取求证 | [版本核验](../sillytavern-api-reference/references/worldbook-version-verification.md) |
| 类型化目标表、别名映射、状态作用域与缺值规则 | [目标与状态约定](../sillytavern-database-rolecards/references/worldbook-target-state-contract.md) |
| 超大卡多控制器去重与按需性能审计（日常写卡不执行） | [世界书输出预算](../sillytavern-rolecard-performance/references/worldbook-output-budget.md) |
| 隔离宿主探针与最终请求载荷抓包 | [隔离运行检查](../sillytavern-runtime-debug/references/worldbook-isolated-runtime-checks.md) |
| 局部组件更新、旧卡拆包与成品导出校验 | [组件更新](../sillytavern-component-update/SKILL.md)、[卡片打包流程](../sillytavern-card-pipeline/SKILL.md) |

世界书激活与模板求值均为只读消费环节，不直接改写持久化状态。
