---
name: sillytavern-render-regex-pipeline
description: "用确定性夹具校验并逐阶段追踪 SillyTavern 正则行为，覆盖来源位置、显示态/提示词态与卡片原始消息阶段、楼层深度、启用开关及可选布尔标记。适用于编写或排查角色局部正则 JSON、比对卡片与酒馆助手两套正则方言、宿主外复现替换结果，以及定位规则在哪个阶段生效或被跳过。离线运行器结果不能替代真实 SillyTavern 引擎验收。"
---

# SillyTavern 渲染正则校验与阶段追踪

<!-- tw-guidance-entry:begin -->
## 通用沟通规则

遵循 [TW 大白话与用户引导规则](../consult-tavernweave-library/references/communication-and-guidance.md)：术语首次出现时说明含义，沿用用户选定的新人/入门/熟练/老手挡位，各挡位均需讲清必要改动与故障。Soul 与文本精修模式不会关闭此基线。
<!-- tw-guidance-entry:end -->

<!-- tw-plugin-runtime-entry:begin -->
## 插件运行环境

通过插件、云端宿主或远程机器运行本技能时，先阅读[插件执行约定](../consult-tavernweave-library/references/plugin-runtime.md)，执行宿主特定命令前先核查宿主、工具与持久化能力，保持本技能的职责、授权与验收边界。
<!-- tw-plugin-runtime-entry:end -->

修改正则前，通过 `$consult-tavernweave-library` 的 `sillytavern-render-regex-pipeline` 路线加载 A0 与渲染/正则指南，并将结构校验、离线替换回放与真实酒馆引擎验收分开记录。

## 1. 确认正则方言与宿主版本

1. 记录目标环境的 SillyTavern 与 Tavern Helper 版本（版本敏感细节通过 `$sillytavern-api-reference` 核实，不凭记忆换算数字 `placement` 编码）；
2. 区分卡片原生 `RegexScriptData`（驼峰命名）与酒馆助手 `TavernRegex`（下划线命名），保留原件并在副本上运行测试；
3. 对照[正则字段与三态规则约定](references/tavern-regex-contract.md)核查字段含义，判断阶段等效性前先读[渲染阶段边界说明](references/render-stages.md)。

## 2. 结构校验、确定性回放与阶段追踪

1. **前置结构校验**：

```text
node <skill-root>/scripts/validate-tavern-regex.mjs regex.json
```

拦截非法 JSON、缺失或重复 ID、越界深度区间及无法编译的正则模式。空字符串与纯空白替换文本均合法并原样保留；`markdownOnly` 与 `promptOnly` 可同时为 `true`（分别启用显示态与提示词态），两者同为 `false` 或缺省时落入卡片原始消息阶段；已弃用或未知字段如实报告但不擅自删除。

2. **运行确定性替换夹具**：

每条夹具须声明输入文本、对应方言的选择字段（卡片规则填整数 `placement`，助手规则填 `source`，混合规则集两者皆填）与目标阶段；测深度边界时补 `depth`，需断言输出时填字符串 `expected`（省略 `expected` 则归为纯追踪用例，与断言通过数分开统计）：

```text
node <skill-root>/scripts/run-regex-fixtures.mjs --regex regex.json --fixtures fixtures.json
```

运行器仅按声明条件与 JavaScript 正则语义执行替换，不模拟宏展开、Markdown 渲染、提示词拼装、宿主内部裁剪、外部扩展顺序或未公开宿主逻辑。

3. **输出逐阶段追踪链**：

```text
node <skill-root>/scripts/trace-render-pipeline.mjs --regex regex.json --fixtures fixtures.json
```

按以下固定链路核对命中或跳过原因：

```text
input -> enabled -> source/placement -> destination -> depth -> pattern -> output
```

若离线回放与真实酒馆表现不一致，以真实宿主为准，转交 `$sillytavern-runtime-debug` 记录已装版本、实际导入规则、楼层、来源/目标阶段及控制台证据。

## 3. 交付报告与随附资源

报告须列明：正则方言、目标版本、断言通过数、跳过的阶段、离线未覆盖的宿主语义及待补真机检查项。

- `scripts/validate-tavern-regex.mjs`：校验卡片与酒馆助手正则 JSON 结构。
- `scripts/run-regex-fixtures.mjs`：执行确定性替换夹具断言。
- `scripts/trace-render-pipeline.mjs`：输出逐阶段 JSON 追踪轨迹。
- `references/tavern-regex-contract.md`：字段与布尔标记契约。
- `references/render-stages.md`：离线运行器与真实宿主的阶段差异说明。
