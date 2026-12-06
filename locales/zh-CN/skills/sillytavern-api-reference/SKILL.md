---
name: sillytavern-api-reference
description: "在编写或审查角色卡自动化逻辑前，核实 SillyTavern、Tavern Helper / JS-Slash-Runner、STScript、宏、提示词注入、世界书、EJS、MVU 及运行时库的准确接口签名与版本能力边界。适用于查询函数签名、事件载荷、斜杠命令语法、变量作用域、消息楼层读写、生成参数、全局符号归属与远程加载器。"
---

# SillyTavern 接口与版本能力核查

<!-- tw-guidance-entry:begin -->
## 通用沟通规则

遵循 [TW 大白话与用户引导规则](../consult-tavernweave-library/references/communication-and-guidance.md)：术语首次出现时说明含义，沿用用户选定的新人/入门/熟练/老手挡位，各挡位均需讲清必要改动与故障。Soul 与文本精修模式不会关闭此基线。
<!-- tw-guidance-entry:end -->

<!-- tw-plugin-runtime-entry:begin -->
## 插件运行环境

通过插件、云端宿主或远程机器运行本技能时，先阅读[插件执行约定](../consult-tavernweave-library/references/plugin-runtime.md)，执行宿主特定命令前先核查宿主、工具与持久化能力，保持本技能的职责、授权与验收边界。
<!-- tw-plugin-runtime-entry:end -->

先通过 `$consult-tavernweave-library` 的 `sillytavern-api-reference` 路线调取最小相关指南集作为检索线索，再对照已安装运行环境或锁定版本的源码核实符号（仅在任务需要写文件时加载 A0）。[核心事实参考](references/core-facts.md)是带日期的公开快照索引，不冒充任意最新版的固定规范；涉及世界书模板读取、消息窗口或状态注入提示词时，按需查阅 [E03 版本核验](references/worldbook-version-verification.md)。

## 1. 区分六类运行时接口层

选接口前先锁定操作所属的运行层，同名或近似全局符号不可跨层混用：

| 接口层 | 适用操作 | 首要权威依据 |
| --- | --- | --- |
| SillyTavern 核心 | 宿主上下文、原生事件、消息渲染与扩展接口 | 已装 SillyTavern 版本的源码与官方文档 |
| Tavern Helper / JS-Slash-Runner | 消息楼层、变量、生成、提示词注入、世界书与 iframe 辅助函数 | 与已装酒馆助手版本匹配的声明文件与文档 |
| STScript | 斜杠命令管道、闭包、快速回复与作用域变量 | 运行中酒馆实例的命令帮助或同版本参考 |
| 宏（Macros） | 提示词拼装期文本替换与轻量变量读取 | 运行中酒馆实例的宏帮助或同版本参考 |
| ST-Prompt-Template | EJS 模板求值与提示词模板语法 | 已装扩展版本及其上游对应文档 |
| MVU / MagVarUpdate | 结构化 `stat_data`、更新块解析、替换与生命周期事件 | 已装 MVU 全局对象、同版本类型声明与上游源码 |

## 2. 七步核验流程与可信度分级

1. **采集版本与能力**：酒馆助手环境优先调用 `getTavernVersion()` 与 `getTavernHelperVersion()`，并用 `typeof`、`Object.keys` 或官方文档记载的就绪方法探测可选模块。
2. **厘清交付路径**：区分宿主内置、随卡内嵌与远程动态加载，不凭单条 `import` 或全局符号反推玩家需要手工装包。
3. **按优先级查证**：已装运行时源码 / 带版本号官方文档 → 同版本类型声明 → [核心事实参考](references/core-facts.md)。
4. **原样摘录签名**：精确核对函数名、参数结构、返回类型、事件常量与命令语法，**严禁凭记忆默写**。若用户未提供目标符号或版本信息，先给出简短补充询问与安全探测方案，不拿 `main / beta` 浮动分支代码冒充定版答案。
5. **版本敏感处附简短溯源块**：

   ```text
   symbol: updateWorldbookWith
   surface: Tavern Helper
   applies_to: 检测到的扩展版本或声明快照
   provenance: 公开上游 URL 加固定提交哈希与路径，或已确认的本地运行时源码
   confidence: high | medium | low
   runtime_check: 已执行的检查，或仍待真机核验的原因
   ```

6. **最小受控实现**：选用作用域最小的受支持接口并补齐能力缺失兜底，不暗中退回宿主私有 DOM、已废弃 API 或错误持久化作用域。
7. **在目标上下文实测**：浏览器顶层控制台可见的全局对象，不代表在消息 iframe、脚本 iframe、提示词模板或 STScript 管道内同样可见。

**可信度三级判定**（类型声明仅能确认拼写与名义类型，触发时机与副作用仍需实测）：
- **高（High）**：出自同版本运行时源码、带版本官方文档，或已在目标宿主实测印证的声明。
- **中（Medium）**：仅见于声明文件、更新日志、单一来源或相邻版本；须补能力探测或真机测试。
- **低（Low）**：纯推断、多源冲突或版本不明；严禁直接照此编码，先排清分歧。

## 3. 关键编码规范与资料冲突裁定

- **宿主与世界书接口**：优先使用 Tavern Helper 封装接口，仅在其未覆盖的核心状态上读取 `window.SillyTavern.getContext()`；核实版本后方可混用注入全局函数与 `window.TavernHelper` 属性。世界书统一采用现行 `WorldbookEntry` 接口族（`getWorldbook`、`replaceWorldbook`、`updateWorldbookWith`、`createWorldbookEntries`、`deleteWorldbookEntries`），新代码禁用废弃旧接口，优先做单条目增量更新以保留未知字段、条目 ID 与作用域。
- **生成、楼层与 MVU**：区分 `generate` 与自带提示词序列的 `generateRaw`（两者均不默认创建常规聊天轮次或自动跑 MVU 解析）；涉及备选回复页时传 `include_swipes: true` 并在写后选用最小 `refresh` 范围。使用 `Mvu` 前先等待就绪，事件监听一律引用导出的事件常量（兼容上游历史拼写固定值）。随卡固化的 MVU Zod 加载脚本属卡片资产，其拉取的 Git/CDN 模块属远程运行时交付（记录固定 URL/版本、备用镜像与就绪探测，不让玩家另行手工安装 Zod）。
- **宏、STScript、清理与脱敏**：带写变量副作用的宏可能在预览、swipe 或重绘时意外触发，时序敏感写入改走显式事务；严格保留 STScript 管道、命名参数、引号与闭包定界符（`/send` 仅插入消息，不自动触发回复生成）；跨操作存活的监听器、提示词注入与定时器必须配对清理；日志与示例严禁泄露 API Key、鉴权凭据、扩展配置或私人聊天记录。
- **多源冲突裁定顺序**：核对是否同一运行层与同一版本 → 目标运行环境实装源码优先 → 精确拼写以原始声明或命令/宏参考优先于二手概述 → 仍有歧义时下调可信度并给出最小探测脚本。

## 4. 输出交付要素

涉及接口的解答或补丁须列明：依赖清单及其交付类别（宿主提供 / 随卡内嵌 / 远程加载 / 可选 / 区域备选 / 仅开发期）、检测或假定的版本号、核心符号的权威出处、对应执行上下文的代码，以及仍需补做的能力探测或真机验证项（不把静态代码核查宣称为消息创建、事件时序、iframe 互通或 MVU 持久化的实机证明）。
