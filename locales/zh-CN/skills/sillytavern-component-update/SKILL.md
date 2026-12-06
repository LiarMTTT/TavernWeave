---
name: sillytavern-component-update
description: "构建并校验最小粒度的 SillyTavern 角色卡单组件更新，明确区分单组件交付与整卡重封边界。适用于单独修改角色局部正则、酒馆助手脚本、脚本文件夹或世界书并导出可直接导入的热测 JSON，或准备整卡组装交接件。未经明确授权不重打整张角色卡；整卡组装与封包交由 sillytavern-card-pipeline 负责。"
---

# SillyTavern 角色卡组件最小增量更新

<!-- tw-guidance-entry:begin -->
## 通用沟通规则

遵循 [TW 大白话与用户引导规则](../consult-tavernweave-library/references/communication-and-guidance.md)：术语首次出现时说明含义，沿用用户选定的新人/入门/熟练/老手挡位，各挡位均需讲清必要改动与故障。Soul 与文本精修模式不会关闭此基线。
<!-- tw-guidance-entry:end -->

<!-- tw-plugin-runtime-entry:begin -->
## 插件运行环境

通过插件、云端宿主或远程机器运行本技能时，先阅读[插件执行约定](../consult-tavernweave-library/references/plugin-runtime.md)，执行宿主特定命令前先核查宿主、工具与持久化能力，保持本技能的职责、授权与验收边界。
<!-- tw-plugin-runtime-entry:end -->

以选定组件为最小修改单元，直接从工程源码导出酒馆可导入的独立 JSON 供快速热测，无需编写额外的中间规格 JSON，也不顺手重打整张角色卡。

## 1. 明确交付边界与目标组件

动手前确认本次交付模式（未获整卡重封指令时默认只导单组件，不擅自重打整卡 PNG/JSON）：
- **`component`（单件热测）**：仅输出可直接拖入酒馆覆盖测试的单本世界书、单条局部正则或单个酒馆助手脚本/文件夹 JSON，不改写整卡成品包；
- **`full-card`（整卡更新）**：在工程内完成组件修改后，交由 `$sillytavern-card-pipeline` 执行整卡回读核验导出。

边界约定见[组件更新契约](references/component-update-contract.md)，局部正则与助手脚本字段结构见[可导入格式规范](references/importable-formats.md)。按稳定 `id` 定位组件，完整保留未知扩展字段、按钮配置与启用开关；宿主版本敏感字段按需通过 `$sillytavern-api-reference` 核实。

## 2. 零配置单件热导出（`tw_card.py export-item`）

在标准角色卡工程中，直接使用 `tw_card.py export-item` 一键导出可导入酒馆的独立 JSON：

```sh
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" export-item ./my-card --worldbook --out ./staging
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" export-item ./my-card --regex "<组件ID或规则名>" --out ./staging
python -X utf8 "<pipeline-skill>/scripts/tw_card.py" export-item ./my-card --script "<组件ID或脚本名>" --out ./staging
```

若维护散装独立组件文件（无 `card.json` 工程），直接核查输出为合法 UTF-8 JSON、稳定 `id` 唯一、正则模式可正常编译、助手脚本正文非空且不含裸 `</script>` 闭合标签，且 `component` 模式下零整卡产物。静态检查通过后，真实导入、正则阶段与运行交互按需交 `$sillytavern-runtime-debug` 在酒馆内验证。

## 3. 交付报告与参考资料

报告列明：交付模式（`component` 或 `full-card`）、已改源文件、导出的单件 JSON 路径、未触碰范围及待测酒馆导入项。

- [组件更新契约](references/component-update-contract.md)：单件与整卡边界约定。
- [可导入格式规范](references/importable-formats.md)：局部正则与酒馆助手脚本可导入 JSON 结构。
