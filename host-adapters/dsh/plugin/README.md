# TavernWeave X DSH

TavernWeave 的 DeepSeek Harness（DSH）插件包。

- 一个可选 Agent 预设 **TavernWeave X DSH**（preset id: `tavernweave`）；
- 包内包含 TavernWeave 的 **24 个 Skill**（不依赖用户先装技能包），含 `tw-25d-map-builder` 地图入口与 `mvu-runtime` 时序修复；
- 自动注入 **TavernWeave Host Front Door**（不再要求写 `AGENTS.md`）；
- 包内同时携带 **神之手 DSH 客户端面板**：Skill 轮盘、完整浮窗、世界书、前端设计＆动效数据库、项目/卡管理；一次安装，不再单独装第二个 UI 包；
- 新版 DSH 的空白会话中，神之手与轮盘开关位于 Soul 旁，开始对话后移至会话头。轮盘显示偏好保存在本机。**设置 → TavernWeave** 提供三个运行时热切换开关（`enabled` 总开关、`injectSkills`、`injectFrontDoor`），无需重启 harness；
- DSH preset 摘要写明“24 个角色卡与地图工程 Skill、Host Front Door 与精简工具组合”，便于在选择 preset 时看清包内能力和工具边界；
- 安装/升级/卸载走 DSH 自己的插件机制（bundle patch），不复制文件到用户技能目录。

## 要求

- 本包声明 DeepSeek Harness `>=0.2.1-rc.2 <0.5.0-0`。DSH 0.4 使用宿主已认证的所有者身份访问神之手。旧版仍沿用原有认证接口。
- 安装后新建会话，在 Agent preset 选择器里选择 **TavernWeave X DSH**。

## 安装（DSH 桌面版）

1. 选择与当前版本匹配的发行资产，解压 ZIP 或保留 `.tgz` 文件。
2. 侧栏 **插件 → 添加插件 → 安装第三方插件**；
3. 选择本包（本地目录 / `.tgz`）；
4. 安装完成后启用该 bundle；
5. 新建任务，选择 **TavernWeave X DSH** preset。

## 安装（CLI / Web profile）

```sh
dsh plugin --profile <profile> add <包名|git 地址|tarball|本地路径>
```

`desktop` profile 由 Desktop shell 管理，不要直接用 `dsh plugin --profile desktop`。

## 卸载

在插件页停用并移除 **TavernWeave X DSH** bundle；或用 `dsh plugin --profile <profile> remove liarmttt-tavernweave-dsh`。
卸载后不残留技能目录或全局指令文件。

## 行为边界

- 提供 Skill、前门口径、可选 preset 和 DSH 客户端面板；不改变 DSH 的模型、账号、网络或权限设置。
- 不实现跨任务偏好持久化；四档大白话引导仍是当前任务内选择，面板轮盘开关只保存在本机。
- 世界书/项目/卡管理只读写用户选定路径；卡内脚本不执行，卡内容不写回。
- 若之前单独装过旧 `godhand-dsh` UI 包，升级到本包前先移除旧包，避免同一套界面重复加载。
- 真实 SillyTavern、模型效果与跨平台验收与安装是不同证据，安装成功不等于这些已通过。
