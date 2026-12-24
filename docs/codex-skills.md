# Codex 使用与安装

TavernWeave 3.3.1 正式版包含 24 个标准 Skill 和对应的 `agents/openai.yaml`。其中第 24 个是[交互地图](../skills/tw-25d-map-builder/SKILL.md)。早先的 3.1.3 包含 23 个。3.3.x 的 Codex 分发脚本从 `.codex-plugin/plugin.json` 派生根目录 `plugin.json`，同时保留兼容清单。两份清单共享同一套技能。参见[版本自查与客户端边界](client-compatibility.md)。

## 先选一种安装方式

- **插件方式**使用宿主当前提供的导入、市场或安装入口。可移植清单按约定发现 `skills/`，旧清单则显式指定该目录。账户侧启用见[统一插件指南](plugin-guide.md)。
- **独立 Skill 方式**：把完整的 24 个 Skill 目录放入当前 Codex 扫描的目录。常用位置是用户级 `~/.agents/skills/`，或目标项目的 `.agents/skills/`。仓库源码自己的 `skills/` 不等于项目级发现目录。

同一环境尽量选一种方式，避免插件、用户目录和项目目录各装一套同名 Skill。已有旧路径安装不要直接删除或迁移，先确认宿主实际加载的来源。`CODEX_HOME` 用于 Codex 配置，并不表示应把新安装目标机械替换成它的 `skills/` 子目录。

发现位置与调用方式依据[官方 Skills 文档](https://learn.chatgpt.com/docs/build-skills)核对；插件格式依据[官方打包文档](https://developers.openai.com/plugins/build/plugins)。现有兼容清单继续保留，不为适配而重命名 Skill 或强制改成另一种插件格式。

## 跨平台独立安装

需要 Python 3.9+。全新目标目录默认安装**简体中文**（`zh-CN`），也可以显式选 **English**（`en`）。两个选项使用相同的 24 个技能 ID、路由、脚本和成品校验，便于中文作者直接阅读 Skill 学会规划世界书、编写角色与开场、设计状态及排查导出报错。馆藏快照原文、接口名与固定口令保持原样。

以用户级目录为例。第一条只读预览，核对路径和 `changedSkills` 后再执行第二条写入。项目级安装将目标改为项目绝对路径下的 `.agents/skills`；Windows 可把 `python3` 换成 `py -3`。

```sh
python3 scripts/install-codex-skills.py --target "$HOME/.agents/skills"
python3 scripts/install-codex-skills.py --target "$HOME/.agents/skills" --apply
python3 scripts/install-codex-skills.py --target "$HOME/.agents/skills" --verify
```

首次安装英文时加上 `--language en`。目标内只保留一套 24 个目录，并在上一级写入 `.tavernweave-language.json` 记录语言和版本。后续更新和核验省略 `--language` 时优先沿用既有记录；旧版无记录英文目录首次升级保留英文，需切中文时显式传入 `--language zh-CN`。安装语言与新人、入门、熟练、老手四档引导偏好分别独立保存。

### 切换、更新和恢复旧版

切换到英文的例子。预览列出会被替换的目录。实际替换需要 `--replace`；原目录保留在 `backup` 指向的位置，备份位于扫描目录之外。对一个已安装版本升级时也先预览，确认变更后以同样方式替换。

```sh
python3 scripts/install-codex-skills.py --target "$HOME/.agents/skills" --language en
python3 scripts/install-codex-skills.py --target "$HOME/.agents/skills" --language en --apply --replace
```

需要回到替换前的内容及语言时，把回执中的实际备份路径代入。第一条列出要恢复的目录；第二条恢复文件和旧语言记录。若后来又更新过版本、编辑过技能，或备份已经损坏，工具会停止并说明原因。恢复时换下来的版本也会保留在扫描目录外。

```sh
python3 scripts/install-codex-skills.py --target "$HOME/.agents/skills" --rollback "<backup directory>"
python3 scripts/install-codex-skills.py --target "$HOME/.agents/skills" --rollback "<backup directory>" --apply
```

`--verify` 对照所选语言的实际文件内容和版本记录。安装器拒绝链接、junction 和重解析目标。普通文件操作失败时会尝试恢复；断电恢复仍要检查保存的目录。`installed-with-cleanup-warning` 表示新内容已经落盘，收尾清理有误，可从回执中的目录继续检查。

### 单独启用宿主入口

独立技能安装仅写所选技能与语言记录。希望 Codex 每个新任务都加载共同说明时，再单独预览宿主入口。以下命令只展示拟写入的受控区块及目标路径，确认后把 `Preview` 改为 `Install`。语言可由 `-SkillRoot` 读取已安装记录，也可显式传 `-Language en` 或 `-Language zh-CN`。已有本地化入口在以后直接检查或升级时会沿用本身的语言。

```powershell
./scripts/manage-host-front-door.ps1 -AgentHost Codex -Action Preview -SkillRoot "$HOME/.agents/skills"
```

从 PowerShell 安装独立技能目录时，`install-tavernweave.ps1` 在全新目标上默认采用 `zh-CN`，也可显式传 `-Language zh-CN` 或 `-Language en`，建议先加 `-WhatIf` 预览。存在本地改动的同名目录需加 `-Replace` 确认替换；`-HostFrontDoorAction` 仍单独控制全局入口写入。`verify-install.ps1` 按目标有效语言与覆盖后的完整文件树核验。

## 实际调用，不只检查文件

独立安装后，在目标项目的新任务里用 `/skills` 或输入 `$` 检查可见条目，再发出一个小请求：

```text
使用 $consult-tavernweave-library 为“角色卡世界书规划”选择最少的相关资料。
先说明当前加载的 Skill 来源；有 Node 时运行随包路由，没有终端时只读对应路由资料，并明确哪些检查没运行。
```

ChatGPT 的插件界面使用当前提供的技能选择入口，不必照搬 CLI 命令。任务里的 `$skill-name` 是调用意图，不是 shell 命令；带插件前缀时采用宿主返回的完整标识。Codex 通常会检测技能变化，未出现时重启后重试；本项目仍要求新任务观察，作为独立于文件安装的验收证据。

验证分开记录：

1. `--verify` 的 `matchedSkills: 23`：安装文件与选定源码匹配。
2. `quick_validate.py`：Skill 格式检查，不证明被选中或正确执行。
3. 当前宿主技能列表：发现状态；记录实际来源，检查重名。
4. 新任务选中技能、读到资料并完成小成果：调用观察。
5. Node／Python、浏览器、真实 SillyTavern、设备和人工验收：各自单独检查，不能相互替代。

## 脚本与资源路径

保留 24 个兄弟 Skill 目录及资源，不要只复制入口文件。`<skill-root>` 始终是当前所用 `SKILL.md` 的真实目录；输入和输出使用项目目录。带空格的路径作为完整参数引用。`skill://...` 只是宿主资源定位符，不能直接交给 Node 或 Python。

从任意项目目录使用一个已解析的绝对路径：

```sh
node "/absolute/skills/consult-tavernweave-library/scripts/query-library.mjs" --skill tavern-card-builder --intent "rolecard" --limit 1
```

没有终端时，Library Skill 可以按其说明只读机器路由与所需资料，报告路由脚本未执行。不能因为插件已加载就假定本机文件、登录态、浏览器或云端运行时可用。

项目指令遵守宿主实际加载链，包括有效的 `AGENTS.override.md`、`AGENTS.md` 与配置的备用名。安装映射不是项目规则的上级权威；见[官方 AGENTS.md 说明](https://learn.chatgpt.com/docs/agent-configuration/agents-md)。

## 维护者回归

```sh
python3 -B scripts/check-codex-locales.py
python3 -B tests/test_codex_skill_install.py
python3 -B tests/test_plugin_packages.py
node --test tests/codex-skill-distribution.test.mjs
node scripts/sync-guidance.mjs --check
```

安装测试使用临时目录，覆盖预览、完整安装、幂等、备份、冲突、并发改动、回滚和路径限制，并从独立安装树运行资料路由及文本精修测试。它不触碰真实用户的 Codex 配置，也不代表已经完成所有操作系统或桌面插件的运行验收。

[制作规则对照表](../locales/authoring-rules.json)用固定 ID 定位许可、例外、成品回读和失败处理等九条双语规则。语言校验检查 24 个技能名称、调用入口、代码示例、链接目标、宿主标记，以及译稿对照过的原文版本。维护者修改共同原文后，先复核对应译文中的许可、禁止、例外、失败和验收条件，再运行 `python3 -B scripts/check-codex-locales.py --record-reviewed` 记录版本。只通过哈希检查不能代表两种语言在每个模型上的行为相同。

2026-12-06 在 Windows 的两个隔离项目中，Codex `0.173.0-alpha.4.1` 分别发现简体中文和 English 的 23 个启用入口；两次返回的技能说明、显示名称、简短说明和默认请求都与当时安装文件一致，每种语言核对 92 个字段。测试配置按绝对路径停用了已有的 23 个同名用户级副本。宿主发现记录保存在[本机双语核对回执](codex-locale-discovery.json)（该回执记录的是改写前初版草稿的发现结果，供留档追溯；最新提交仍需重跑 Codex 实机发现刷新）。这项观察只覆盖该版本的本地发现与元数据读取。
