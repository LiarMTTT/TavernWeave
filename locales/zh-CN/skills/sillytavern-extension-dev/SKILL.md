---
name: sillytavern-extension-dev
description: "为浏览器端 SillyTavern 原生 UI 扩展生成最小脚手架、执行静态清单与版本能力预检，并准备安装冒烟方案。适用于创建或审查扩展 manifest.json、ES 模块入口、生命周期钩子、设置命名空间与能力契约，静态阶段不直接写入正在运行的 SillyTavern 实例。"
---

# SillyTavern 浏览器端 UI 扩展开发

<!-- tw-guidance-entry:begin -->
## 通用沟通规则

遵循 [TW 大白话与用户引导规则](../consult-tavernweave-library/references/communication-and-guidance.md)：术语首次出现时说明含义，沿用用户选定的新人/入门/熟练/老手挡位，各挡位均需讲清必要改动与故障。Soul 与文本精修模式不会关闭此基线。
<!-- tw-guidance-entry:end -->

<!-- tw-plugin-runtime-entry:begin -->
## 插件运行环境

通过插件、云端宿主或远程机器运行本技能时，先阅读[插件执行约定](../consult-tavernweave-library/references/plugin-runtime.md)，执行宿主特定命令前先核查宿主、工具与持久化能力，保持本技能的职责、授权与验收边界。
<!-- tw-plugin-runtime-entry:end -->

创建或修改扩展前，通过 `$consult-tavernweave-library` 的 `sillytavern-extension-dev` 路线加载 A0 与扩展开发指南，把静态项目校验、实际安装写入与运行验收严格分开。

## 1. 确认职责范围与先读后改

本技能仅面向带 `manifest.json` 与浏览器端入口模块的 SillyTavern UI 扩展；其余需求分流如下：
- 角色卡内嵌的 Tavern Helper 脚本 → `sillytavern-component-update`；
- STScript 语法或精确宿主 API 签名核对 → `sillytavern-api-reference`；
- Node / 服务端插件 → 停步并单独立项评估服务端安全边界；
- 扩展装入酒馆后的现场排障 → `sillytavern-runtime-debug`。

未经用户明确授权修改目标酒馆实例前，不得执行安装、更新、重载或启用操作。修改既有扩展前先读完 `manifest.json`、入口模块、样式、构建配置与测试，对照[扩展开发约定](references/extension-contract.md)与[版本能力预检](references/capability-preflight.md)默认保留原扩展 ID、设置命名空间、公开钩子与存储键。

## 2. 最小脚手架预演、静态校验与清理契约

1. **按需预演生成最小骨架（核对输出路径无误后再加 `--write` 落盘，既有工程增量合并不覆盖无关文件）**：

```powershell
node <skill-root>/scripts/scaffold-extension.mjs --spec extension-spec.json --out staging
```

2. **校验扩展清单与宿主版本能力快照**：

```powershell
node <skill-root>/scripts/validate-extension-manifest.mjs --root extension-directory
node <skill-root>/scripts/check-extension-capabilities.mjs --contract capability-contract.json --snapshot installed-snapshot.json
```

已弃用的 Extras 字段记警告，路径越界或缺失入口文件记错误，缺少必需宿主能力直接阻断（单机环境快照仅证明该目标实例，不充当跨版本通用保证）。

3. **同步激活与成对清理**：`manifest.json` 的 `activate` 钩子仅做加载期同步初始化；优先调用公开的 `SillyTavern.getContext()` 而非深挖私有内部模块，用稳定扩展 ID 为设置项与 DOM 节点加命名空间，并为每处事件监听、定时器、提示词注入、宏、函数工具、DOM 挂载及媒体句柄提供确定性卸载清理逻辑。

## 3. 真机待验边界与随附资源

静态校验仅覆盖 JSON 结构、文件路径安全、模块导出与能力声明，无法替代扩展管理器安装、页面重载、真实事件载荷、设置持久化、界面渲染与停用清理的实机测试。交付报告列明：功能范围、目标酒馆版本、增改文件、静态检查与能力核对结果、已弃用字段提醒及待测真机冒烟项。

- [扩展开发约定](references/extension-contract.md)：清单结构、路径边界、钩子、设置与卸载清理规范。
- [版本能力预检](references/capability-preflight.md)：环境快照格式与版本敏感接口核对规则。
- `scripts/scaffold-extension.mjs` / `scripts/validate-extension-manifest.mjs` / `scripts/check-extension-capabilities.mjs`：骨架预演、清单校验与能力比对脚本。
