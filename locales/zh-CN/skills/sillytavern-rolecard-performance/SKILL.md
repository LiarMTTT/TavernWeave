---
name: sillytavern-rolecard-performance
description: "基于可复现的体积、提示词、世界书、正则、助手脚本、内嵌媒体静态预算与实采运行时耗时指标，测量、对比并卡控大型 SillyTavern 角色卡性能。适用于性能审计、建立回归基线、制定发布预算及拟定不破坏原卡语义的最小瘦身方案。"
---

# SillyTavern 角色卡性能测量与预算门禁

<!-- tw-guidance-entry:begin -->
## 通用沟通规则

遵循 [TW 大白话与用户引导规则](../consult-tavernweave-library/references/communication-and-guidance.md)：术语首次出现时说明含义，沿用用户选定的新人/入门/熟练/老手挡位，各挡位均需讲清必要改动与故障。Soul 与文本精修模式不会关闭此基线。
<!-- tw-guidance-entry:end -->

<!-- tw-plugin-runtime-entry:begin -->
## 插件运行环境

通过插件、云端宿主或远程机器运行本技能时，先阅读[插件执行约定](../consult-tavernweave-library/references/plugin-runtime.md)，执行宿主特定命令前先核查宿主、工具与持久化能力，保持本技能的职责、授权与验收边界。
<!-- tw-plugin-runtime-entry:end -->

开展优化前通过 `$consult-tavernweave-library` 的 `sillytavern-rolecard-performance` 路线加载 A0 与大型角色卡、动效性能指南，把馆藏参考、离线静态指标、浏览器采样与真实酒馆实测分开记录；未查清开销归属前绝不盲目删减卡片正文或功能。

## 1. 锁定被测产物、脱敏测量与预算比对

确认清单指定的角色卡 JSON 与对应维护源码，记录文件标识、版本、字节数与对比基线（若仅有 PNG，先提取内嵌卡片 JSON，不拿含封面的 PNG 总字节直接充当数据结构指标）。定阈值前读[静态预算约定](references/static-budget-contract.md)，采耗时样本前读[运行时采样规范](references/runtime-sampling.md)；当原生世界书与模板/控制器共同供稿时，按[共享输出预算](references/worldbook-output-budget.md)做跨条目去重并核实最终请求的实际 Token 数。

1. **生成脱敏静态结构报告（仅含计数、字节与路径，不回显提示词正文、脚本、URL 或内嵌媒体）**：

```powershell
node <skill-root>/scripts/measure-rolecard-performance.mjs --card candidate.json --out candidate-report.json
```

基线与候选包须使用同一脚本版本与同一种输入形态测量，不拿散装源码目录直接对比已打包整卡。

2. **执行硬上限与回归增量卡控**：

```powershell
node <skill-root>/scripts/check-performance-budget.mjs --report candidate-report.json --budget budget.json --baseline baseline-report.json
```

任一指标突破硬上限或超出允许回归增量即判失败（历史基线已超标同样不能豁免硬上限）。真实环境采集的首屏渲染、切页/编辑重绘、切换聊天、打开控制中心与启用媒体等独立场景耗时由 `scripts/validate-runtime-sample.mjs` 校验百分位，严禁用文件字节或本地 Node 耗时捏造运行样本。

若需在真实手机（如 **SillyDroid**）或本机酒馆上实测几百楼长存档的 DOM 膨胀、滑动帧率、主线程长任务阻塞（TBT）及安卓机身热状态（`thermalStatus`）在开启 `ST-Overclocking Engine`（`OCE`）前后的量化差异，配合 `$sillytavern-runtime-debug` 的 [OCE 同网 6 位 PIN 码实机联调与性能发热对比指南](../sillytavern-runtime-debug/references/oce-lan-pin-debug.md) 在**同一 Wi-Fi / 局域网**下采集 **OCE 开启 vs 原版酒馆** 的 A/B 对比报告（`latest-ab-report.json` / `.md`；注：云酒馆暂不支持 PIN 码直连配对，改用 OCE 面板导出的脱敏 `.json` 诊断包离线分析）。

## 2. 先定位归属再拟最小瘦身方案

逐项定位大体积或高耗时来源（常驻提示词、世界书条目、复杂正则、助手脚本、内嵌 base64 媒体、远程加载器、双份冗余载荷或宿主 DOM 重绘），给出保留稳定 ID、绑定关系、触发顺序、降级逻辑与未知字段的最小可逆优化建议：单改组件转交 `sillytavern-component-update`，重打整卡转交 `sillytavern-card-pipeline`，真机卡顿定位转交 `sillytavern-runtime-debug`。

报告列明：候选件与基线标识、各项指标差值、超限失败项、实采样本环境、高开销归属、最小优化方案及待测真机项。

- [静态预算约定](references/static-budget-contract.md) / [运行时采样规范](references/runtime-sampling.md) / [共享输出预算](references/worldbook-output-budget.md)：静态阈值、采样百分位与世界书去重预算规范。
- `scripts/measure-rolecard-performance.mjs` / `scripts/check-performance-budget.mjs` / `scripts/validate-runtime-sample.mjs`：脱敏测量、预算回归与实采耗时校验脚本。
