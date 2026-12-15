---
name: sillytavern-card-pipeline
description: "通过标准 tw_card.py 工具链或项目既有脚本，执行 SillyTavern 角色卡工程初始化、半途套件加装、旧卡拆包、实时监听构建、JSON/PNG 双载荷独立回读导出与发布前校验。适用于查看卡片结构、固化入项套件、拦截漏打包组件及准备阶段检查点或正式发布；探索性沙盒拆卡与共享组件库维护请使用 sillytavern-card-components。"
---

# SillyTavern 角色卡开发与打包流程

<!-- tw-guidance-entry:begin -->
## 通用沟通规则

遵循 [TW 大白话与引导规则](../consult-tavernweave-library/references/communication-and-guidance.md)。术语首次出现时要解释，沿用用户选定的新人/入门/熟练/老手挡位，并在任何挡位都讲清需要说明的改动和故障。Soul 和文本精修模式都不会关闭这套基础规则。
<!-- tw-guidance-entry:end -->

<!-- tw-plugin-runtime-entry:begin -->
## 插件运行环境

通过插件、云端宿主或远程机器运行本技能时，在开始时阅读[插件执行契约](../consult-tavernweave-library/references/plugin-runtime.md)，并在运行依赖特定宿主的命令之前，按契约检查宿主、工具和持久化能力。继续遵守本技能的适用范围、授权关口和验收关口。
<!-- tw-plugin-runtime-entry:end -->

已有成熟构建脚本的仓库优先沿用原有工具链；新建工程或维护单张 `.png / .json` 卡包时，使用随包的[卡片工程与固化套件指南](references/starter-project.md)（`scripts/tw_card.py`，兼容 `scripts/starter.py` 入口）。配置文件、可编辑源码与 `dist/` 构建产物分开存放。

写入、拆包或导出前，通过 `$consult-tavernweave-library` 按 `sillytavern-card-pipeline` 路由核对 A0 与对应构建指南。按[验收证据台账](references/acceptance-ledger.md)分层记录静态检查、离线成品、真实 SillyTavern 表现与作者确认结果；自动化流程不自行标记 `driver-accepted`。

## 1. 目标阶段与只读边界

- **严格只读探查**：`tw_card.py inspect <卡包>` 与 `tw_card.py check <工程> <候选产物>` 全程零磁盘写入、零时间戳改动；探查外部仓库构建脚本时同样遵守[工具适配器契约](references/tool-adapter-contract.md)的无写入要求。
- **区分交付范围**：明确当前任务属于源码迭代、实时监听、单组件导出（仅导出局部正则或脚本时交由 `$sillytavern-component-update`）、整卡导出，还是公开发布候选，不在未获整卡打包请求时顺手重打整卡。

## 2. 单一配置源与套件入项固化

按[配置档与契约职责](references/configuration-contracts.md)保持单源维护：
- `card.json` 管理卡片元数据、主卡型（`text` 或 `mvu`）与 `kits` 文件哈希锁；`worldbook/manifest.json` 管理全书默认参数（`scan_depth: 2`、双向关闭原生递归）与单条目开关；无头 `.md` 文件承载正文；`[InitVar]` 作为唯一业务初值源。
- **套件入项固化（`kits/`）**：`init --with` 与 `add-kit` 将通用套件文件直接拷入角色卡工程 `kits/` 目录，换电脑无旧版套件也能原样导出；需要升级套件版本时显式执行 `update-kit`。
- **世界书默认命名**：新建工程默认绑定 `<卡名> v<主版本>`，防止玩家酒馆内已有同名旧世界书时静默跳过导入提示。

## 3. 按改动影响校验与原子化导出

按[影响范围与发布门槛](references/release-gate.md)执行校验：
- **先暂存回读，通过再落盘**：`tw_card.py export` 先在暂存区生成 JSON 与 PNG，独立解码 PNG 块（校验 `chara`，若原图带 `ccv3` 同步写回并逐字段比对一致）、核验世界书绑定、父脚本夹开关继承与局部正则状态；全部通过后才更新 `dist/<安全卡名>.{png,json}`、`dist/.tw-state.json` 与 `dist/archive/<sha256>/`，报错时保留上一份合格成品不覆盖。
- 改动地图时，复核[$tw-25d-map-builder](../tw-25d-map-builder/SKILL.md)的预览、资源路径、嵌入入口、存档隔离和返回路线。整卡导出与回读仍由本管线负责，地图编译器单独通过不能证明整卡完好。
- **区分包内完备与真机执行**：离线导出通过仅证明卡包载荷完整，不代表宿主已放行运行；涉及首次导入确认框、远程镜像加载与多轮变量落盘时，交由 `$sillytavern-runtime-debug` 在真实 SillyTavern 中闭环验证。

## 4. 交付汇报内容

简明列出：主类型与能力标记、已验证的 JSON/PNG 路径与 SHA-256、工程内嵌套件与宿主/远程依赖、干净酒馆首次导入放行项，以及尚未执行的真机或试玩检查。
