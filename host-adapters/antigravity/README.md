# Antigravity / AGY 适配说明

本适配将全部 23 个 TavernWeave Skill、由维护源生成的常驻前门规则（`rules/AGENTS.md`）、插件图标（`assets/logo.svg`）以及面向 Antigravity 2.0 桌面端、CLI 与 IDE 的 `tavernweave` 原生代理打包为独立 Antigravity 插件，默认构建**简体中文版（`zh-CN`）**，支持切换**英文版（`en`）**。

插件默认不预设长期引导挡位，也不自动开启持续洗稿。静态构建校验、客户端加载与真实 SillyTavern 宿主验收严格分门记录。

---

## 一、快速安装（两种方式任选）

### 方式 A：直接解压发行包（推荐，免 Node 构建）

下载对应语言的 Antigravity 发行压缩包（简体中文版 `TavernWeave-Antigravity-v<版本>.zip`，英文版 `TavernWeave-Antigravity-en-v<版本>.zip`），解压得到 `tavernweave-agent-skills/` 目录后任选一种安装路径：

1. **命令行安装并严格校验**：
   ```sh
   agy plugin validate "./tavernweave-agent-skills" --strict --json
   agy plugin install "./tavernweave-agent-skills"
   agy plugin list --json
   ```
2. **手动放入插件目录**：
   - 全局生效：放入 `~/.gemini/config/plugins/tavernweave-agent-skills/`
   - 单项目生效：放入 `<项目根目录>/.agents/plugins/tavernweave-agent-skills/`

在 Antigravity 桌面端可通过侧边栏 **Customizations -> Installed**（或对话内链接 `[tavernweave-agent-skills](customization://tavernweave-agent-skills)`）随时开关管理。启用插件后，默认主智能体会话即自动挂载 `rules/AGENTS.md` 常驻前门与全部 23 个 Skill，无需手动切换智能体预设；若手动选择 `tavernweave` 智能体预设（或将其作为后台子代理调用），同样具备完整的文件读写、终端执行、子代理委派与 MCP 工具链。

### 方式 B：从源码仓库构建

需要 Node.js 22 或更新版本，在源码仓库根目录执行：

```sh
# 校验中英双语维护源
node scripts/build-antigravity-plugin.mjs --check

# 构建默认简体中文版（输出至 dist/TavernWeave-Antigravity-v<版本>/）
node scripts/build-antigravity-plugin.mjs

# 构建英文版（输出至 dist/TavernWeave-Antigravity-en-v<版本>/）
node scripts/build-antigravity-plugin.mjs --language en
```

也可传 `--output-dir <新目录>`；构建器拒绝覆盖已有目录。不要把源码仓库根目录直接传给 `agy plugin install`（仓库根目录服务于 Claude/Codex 多宿主结构）。

生成包目录结构：
- `plugin.json`：Antigravity 独立插件原生清单（含 `logo` 与双语 `suggestedPrompts`）。
- `assets/logo.svg`：128x128 矢量图标（适配明暗双主题）。
- `skills/`：叠加对应语言包的 23 个纯净 Skill（已剥离 Codex 专属 `agents/openai.yaml`）。
- `rules/AGENTS.md`：从 `locales/<语言>/host-adapters/tavernweave-front-door.md` 自动生成的常驻前门规则。
- `agents/tavernweave.md`：面向 Antigravity 2.0 / 2.40+ 桌面端与 CLI 的原生代理（显式声明 `read_file`、`write_file`、`edit_file`、`run_command`、`manage_task`、`search_web`、`ask_question`、`invoke_subagent`、`call_mcp_tool` 等完整原生工具白名单并开启 `inheritMcp: true`，避免 AGY 2.40+ 下省略 `tools` 退化为默认只读工具集）。
- `build-receipt.json`：离线构建回执。

---

## 二、同机并存 Codex（`~/.agents/skills`）的防重与优先级说明

Antigravity 会按优先级扫描项目及用户主目录下的 `.agents/skills/`，再加载 `~/.gemini/config/plugins/`。若同一台电脑同时为 Codex 安装了 `~/.agents/skills/<23 个同名技能>`：
1. Antigravity 会在 `<skills>` 列表中同时注入两份同名技能描述（额外占用约 11 KB 上下文），且 `~/.agents/skills/` 的优先级高于全局插件目录；
2. 本插件的 `rules/AGENTS.md` 与 `agents/tavernweave.md` 已明确要求模型在双路径并存时优先读取 `tavernweave-agent-skills/skills/<skill>/SKILL.md`；
3. 可随时运行无损诊断命令检查本机是否存在同名双份目录：
   ```sh
   node scripts/build-antigravity-plugin.mjs --diagnose-env
   ```
   若两套客户端同机使用，升级 TavernWeave 时建议同步运行 `install-codex-skills.py` 更新 `~/.agents/skills/`，或通过 `CODEX_HOME` 为 Codex 隔离独立目录。

---

## 三、长期引导挡位与持续洗稿管理

两个随包管理器均支持 `--host antigravity`，保留显式授权、仅预览受控区块、预览令牌、自动备份与无关内容保护：

- **默认目录自动定位（仅限只读 `check`）**：在客户端作用域（`--scope client`）执行只读查询（`--action check` 或省略 `--action`）并省略 `--scope-root` 与 `--target` 时，自动定位 `~/.gemini` 并扫描累计规则文件（`AGENTS.md`、`GEMINI.md`、`config/AGENTS.md`、`config/GEMINI.md`），若其中某一份已含受控区块则自动选中该文件，均未设置时报告 `~/.gemini/AGENTS.md` 为候选目标；执行任何变更或预览操作（`preview` / `set` / `enable` / `disable`）时，**必须显式传入经核实的绝对路径 `--scope-root` 与 `--target`**，防止误写非预期指令文件：
  ```sh
  # 直接查询当前保存的引导挡位（只读，不创建目录或文件）
  node "<consult-skill-root>/scripts/manage-guidance-preference.mjs" --host antigravity

  # 直接查询客户端持续洗稿状态（只读）
  node "<rewrite-skill-root>/scripts/manage-rewrite-policy.mjs" --host antigravity --scope client
  ```
- **工作区作用域（`--scope workspace`）**：只读 `check` 省略 `--scope-root` 时默认取当前工作目录并扫描当前目录及 `.agents/` 下的 `AGENTS.md` / `GEMINI.md`（同时向上检查至 Git 仓库根目录防止跨层级重复区块）；`preview` / `enable` / `disable` 同样要求显式传入 `--scope-root` 与 `--target`。
- 自定义 `rules.json` 或 `@[label](path)` 外部包含文件仍保持人工核对保护，不擅自改写。

---

## 四、验证门禁与实机边界

```sh
node --test tests/antigravity-plugin.test.mjs tests/antigravity-persistence.test.mjs
agy plugin validate "<生成目录或发行ZIP>" --strict --json
```

`agy plugin validate --strict --json`（已在 `agy 1.5.12` 实测）应报告 `23 skills, 1 agent, 1 rule, 0 hooks`，且 `findings: []`（零错误、零警告、零提示）。

源仓库保留 `validation-20261104.json` 脱敏交互快照与 `tests/replay/runs/2026-11-04-agy-validation/` 书面复核记录。离线包构建、CLI 严格校验与新会话真实宿主加载、真实 SillyTavern 运行、人类验收（`driver-accepted`）各自独立，不以静态校验冒充实机验收。
