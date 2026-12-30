# TavernWeave X DSH（DeepSeek Harness 插件包）

3.3.3 正式版包含 24 个 TavernWeave Skill、Host Front Door、可选的 `tavernweave` Agent 预设，以及神之手 DSH 客户端面板（Skill 轮盘、完整浮窗、世界书、前端设计＆动效数据库、项目/卡管理）。

> 旧的 TW Lite 离线预设（`tw-lite-entry` / `tw-lite-full` / `tw-lite-contract.json`）自 2.1.0 起已移除，不再维护。仓库历史里仍可追溯。

## 组成

| 文件 | 作用 |
|---|---|
| [`plugin/index.js`](plugin/index.js) | Host 插件：注册 24 个 Skill（带资源基目录）、注入 Host Front Door |
| [`plugin/cordis.patch.yml`](plugin/cordis.patch.yml) | Bundle patch：插入 `tavernweave` preset（摘要写明“24 个角色卡与地图工程 Skill、Host Front Door 与精简工具组合”，含 persona/instructions/终端/fs/skill/ask-user/present/compaction） |
| [`plugin/package.template.json`](plugin/package.template.json) | 包元数据模板，构建时写入版本号 |
| [`plugin/locale/`](plugin/locale/)、[`plugin/icon.png`](plugin/icon.png) | 插件页展示元信息 |
| [`dsh-plugin-contract.json`](dsh-plugin-contract.json) | 机器合同：审计版本、组成、安装/卸载、运行时门禁 |
| [`../../scripts/build-dsh-plugin.mjs`](../../scripts/build-dsh-plugin.mjs) | 生成 `.tgz` 发行资产并做包内校验 |

神之手和轮盘开关在空白会话中位于 Soul 旁，开始对话后位于会话头。轮盘显示偏好保存在本机。**设置 → TavernWeave** 提供三个运行时热切换开关（`enabled` 总开关、`injectSkills`、`injectFrontDoor`），改动即时生效且不重挂插件。

## 安装

### 桌面版（DSH Desktop）

1. 下载 [TavernWeave-DSH-v3.3.3.tgz](https://github.com/LiarMTTT/TavernWeave/releases/download/v3.3.3/TavernWeave-DSH-v3.3.3.tgz)，或使用 [npm 包](https://www.npmjs.com/package/liarmttt-tavernweave-dsh/v/3.3.3) `liarmttt-tavernweave-dsh@3.3.3`。若旧包来自本地文件且提示已安装，先在插件页停用并移除旧 TW，保留 DSH 的配置和工作区。
2. 侧栏 **插件 → 添加插件 → 安装第三方插件**；
3. 填入包名或 `.tgz` 的本地路径，完成安装并启用 bundle；
4. 新建任务 → Agent preset 选择 **TavernWeave X DSH**。

### CLI / Web profile

```sh
dsh plugin --profile web add liarmttt-tavernweave-dsh@3.3.3
```

`desktop` profile 由 Desktop shell 管理：Desktop 自带运行时的 `dsh plugin --profile desktop ...` 可以执行；通过 npm 安装的 `dsh` CLI 会拒绝该 profile。普通用户优先在插件页操作。

## 与现有 TW 包的关系

- Codex / Claude Code 的 ZIP 与技能包安装方式**保持不变**；Claude Code 通过插件市场安装时，前门由插件的 SessionStart hook 注入、`tavernweave` agent 对应本包的 preset（见仓库 README 的“Claude Code 插件”）；
- DSH 使用本插件包，不再需要把 `skills/` 复制到 `.agents/skills`；
- 若已有全局指令，先检查新任务中哪些入口实际生效。需要避免重复时可在 DSH 设置中切换 TW 前门，保留其他客户端的配置。

## 版本与验证记录

- [#16](https://github.com/LiarMTTT/TavernWeave/issues/16) 修复将包的范围更新为 `>=0.2.1-rc.2 <0.5.0-0`。DSH [将预发布版纳入比较](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.4.0-rc.2/packages/boot/app-boot/src/plugin-compatibility.ts)，上限排除了 0.5 的预发布版。版本匹配只决定宿主是否加载插件。
- 旧包即使手工放行版本，也会在工作区和卡片接口收到 `503 connection-unavailable`。按 [DSH 路由迁移指南](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.4.0-rc.2/docs/upgrade-guide/v0.2.2-rc.2/connection-page-peer/guide.zh.md)，新版使用 WebServer 传入的 owner Peer，旧版继续由 `connection.requestRejection` 校验。文件接口缺少认证能力时仍会拒绝访问。
- 当前离线测试覆盖配置开关、提示词与技能供给恢复，包括宿主未转发配置事件时的下一次读取。面板显示与跨任务偏好保存分别核对。
- [历史实机记录](runtime-acceptance.md)对应 TW 2.1.0 和 DSH Desktop 0.2.1-rc.2，检查了插件页、预设选择、23 个技能、前门、Soul 与终端调用。该记录保留在合同的 `evidence` 字段。
- 本次适配已在 DSH Web `0.4.0-rc.2` 和 `0.4.1-alpha.1` 上核对预设切换、24 个技能、面板和文件操作。详见[复测记录](runtime-acceptance.md)。Desktop 0.4、模型调用、跨平台与真实 SillyTavern 仍需独立验证。
