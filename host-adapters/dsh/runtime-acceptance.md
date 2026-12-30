# TavernWeave X DSH 运行时验收记录（进行中）

> 机器合同：[`dsh-plugin-contract.json`](dsh-plugin-contract.json)。在 `runtimeAccepted` 翻转为 `true` 之前，本文件只记录部分证据。

## DSH 0.4 Web 兼容性复测（2026-12-30）

Windows，Node.js 24.22.3。使用包含 [#16 修复](https://github.com/LiarMTTT/TavernWeave/issues/16)的本地构建，包内版本仍为 3.3.2。原发布包不含修复。

1. 在 `0.4.0-rc.2` 用宿主的版本检查复现原清单不兼容。仅放宽测试副本的版本后，登录状态下工作区 GET、POST 和卡片列表仍返回 `503 connection-unavailable`。
2. 给 `0.4.0-rc.2`、`0.4.1-alpha.1` 分别设置空的 `DSH_HOME`，通过 `dsh plugin --profile web add <本地 tgz 绝对路径>` 安装修复包，以 `dsh web --host 127.0.0.1 --port 0 --no-open` 启动。无需版本豁免。
3. Chrome 中在标准模式或智能体模式菜单切换到 **TavernWeave X DSH**，两版均列出 24 个 TW 技能。隐藏轮盘后，空白会话仍可从 Soul 旁打开神之手。切换到资料库和世界书页，再收起面板。资料库页面、脚本、样式和目录均返回 200。
4. 临时样本的工作区读写、项目扫描、卡片列表/读取/检查、世界书选择/读取/保存/版本、MVU 选择/检查和静态资料库均返回 200。工作区未登录返回 401，登录后带非信任来源返回 403。非 owner、已失效身份、旧接口与备份内容另由 `tests/dsh-godhand.test.mjs` 覆盖。

本次未调用模型，未测试 Desktop 0.4、Linux/WSL 或真实 SillyTavern。下文保留早期 SDK 和桌面记录。

## 已完成：SDK JSON-RPC 运行时的真实模型轮次（2026-10-18）

- DSH：`0.2.1-rc.2`（本机安装版 `@deepseek-ai/dsh` 版本）
- 安装路径：把构建出的 `TavernWeave-DSH-v2.1.0.tgz` 解压后，用 bundled `dsh` CLI 安装进隔离 profile：
  `dsh plugin --profile twsdk add link:<extracted package>`（bundle 自动追加到 profile 的 `dsh.profile.bundles`）。
- 由于 `sdk` profile 不含 agent-preset 注册表，测试用 `--patch` 把 host 插件作为全局行挂载；这与正式 preset 路径共享同一个 `index.js` 与同一份打包内容。
- 客户端：自写 JSON-RPC stdio 客户端（`dsh-sdk-acceptance.mjs`），`initialize` 使用 `provider=deepseek-account, model=deepseek-flash, reasoningEffort=max`，向会话发送一条中文提示词。
- 观测结果（会话 `tw-acceptance-1792311534928`）：
  - agent 调用了 `skill` 工具并加载 `consult-tavernweave-library`，工具结果包含完整 Skill 正文与 `<skill_resources>` 目录提示；
  - 会话目录含全部 23 个 TavernWeave Skill（`activate-tavernweave-soul` … `worldbook-design-and-writing`），另有 2 个来自该 profile 自身文件系统 provider 的环境 Skill（非 TW）；
  - 模型在 reasoning 中引用了 **TavernWeave Host Front Door** 的规则，并在正式回复中逐字引用了其中一条英文规则，说明 system-prompt section 注入对模型可见；
  - 单轮 usage：input 2004 / output 1048 / cache-read 11264 tokens（一次小请求）。
- 证据文件（默认工作区，不随仓库分发）：`reviews/dsh-acceptance/sdk-result.json`、`sdk-notifications.json`。

## 第二轮：Soul 模式真实激活（同一 SDK 运行时，2026-10-18）

- 输入：`开启Soul模式`
- 观测（会话 `tw-acceptance-1792312025185`）：
  - agent 调用 `skill` 工具，参数为 `{"name": "activate-tavernweave-soul"}`，并读取 persona-kernel、mode-contract、atong-mode 等随包 references；
  - 执行当时随 2.1.0 包提供的 `scripts/resolve-soul-command.mjs "开启 Soul 模式"`（该独立脚本已于 3.0.0 退役，改由 Soul Skill 契约直接处理），返回 **Soul Mode 已开启（任务级 / Portable，阿瞳）**，并按插件执行合同汇报人格内核、创作者档案与引导挡位未设置；
  - 该轮同时尝试 `pwsh` 时遇到本机 DSH 沙箱 ACL 初始化失败（`SetNamedSecurityInfoW failed (Win32 5)`），agent 如实报告"命令解析脚本没跑通"，没有伪造成功回执。这是测试 profile 的终端沙箱问题，与插件/Skill 加载无关。
- 结论：Skill 目录、`skill` 工具、Soul Skill 的资源相对路径与 Front Door 路由在真实模型轮次中均生效；不包含终端沙箱可用性证明。

## 第三轮：DSH Desktop 图形界面实机验收（2026-10-18）

- 会话：`session-18841be2-eb38-43cc-b6fd-b4c7f4fc537e`，workspace 为 OneDrive 重定向目录（不在仓库记录绝对路径）。
- 观测：
  - 会话日志出现 `agent-preset/selected` → `tavernweave`；界面顶部显示 **TavernWeave X DSH**，插件页已出现该 bundle；
  - 新任务 system-reminder 的 `available_skills` 含全部 23 个 TavernWeave Skill 与 Host Front Door；
  - 用户输入 `开启soul模式`，agent 调用 `skill` 工具加载 `activate-tavernweave-soul`，返回阿瞳 Soul Mode（任务级 / Portable），并如实报告终端命令未跑通；
  - 插件页图标第一版误画成 T+V（显示 `TV`），已改为 TW 字形路径并改为 `icon-tw.svg` 做缓存失效。
- 发现的环境问题（非插件缺陷）：
  - `pwsh` 工具报 `SetNamedSecurityInfoW failed (Win32 5): grantWrite(<workspace>)`，连 `Get-Location` 都失败；
  - 用随包 `diagnose-windows-sandbox-acl` 诊断：路径链上的 OneDrive 重定向根目录是 **reparse point**（OneDrive 重定向目录），脚本按设计拒绝穿越 reparse point 改 ACL，verdict `PRECONDITION`，`nextAction=stop`；报告在 `reviews/dsh-acceptance/acl-recovery/`。
  - 工作区在 OneDrive 重定向目录内时，DSH 的 workspace-write 沙箱无法完成 ACL 授权。解决办法：把该会话切到 **完全权限（full access）**，或把工作区放到非 reparse point 的普通目录（如一个普通本地目录）。
  - 这不是 TavernWeave 插件/Skill 的问题：preset、Skill 目录、Front Door、Soul 激活均已在同一会话生效。

## 第四轮：普通路径的 ACL 修复后，沙箱终端恢复（SDK 复核，2026-10-18）

- 对默认工作区下的 SDK 验收目录运行随包诊断脚本：verdict `PRECONDITION` → 选中 grant 目标 → 备份 DACL → 添加当前用户 FullControl ACE → 复读验证 `writeOwner=true`（`GRANTED`，`nextAction=verify_original_confined_operation`）。
- 同一 SDK 会话随后发送 `开启Soul模式，然后运行 Get-Location 并告诉我结果`：agent 加载 Soul Skill 并进入阿瞳模式，`pwsh` 的 `Get-Location` **执行成功**，返回上述目录；不再出现 `SetNamedSecurityInfoW`。
- 结论：DSH 的 workspace-write 沙箱在普通本地目录上可以通过一次性 ACL 修复恢复；**OneDrive 重定向目录（reparse point）无法这样修复**，需要完全权限或换工作区。

## 第五轮：完全权限下桌面终端恢复（用户实测，2026-10-18）

- 用户在 DSH Desktop 的 TavernWeave X DSH 会话中切换到 **完全权限（full access）** 后，终端命令恢复正常；用户反馈“完全权限测试没问题了”。
- 这说明 OneDrive reparse-point 工作区的问题只是 workspace-write 沙箱授权限制；切完全权限即可正常做 TW 终端工作。默认模式下的限制已记录在合同 `knownEnvironmentIssues`。
- 旧的 `icon-tw.svg` 元数据错误来自正在运行的 DSH 进程缓存；磁盘上的包已改为 `icon.png`，完整重启 DSH 后应消失。

## 尚未完成（转正前必须补）

- DSH Desktop 插件页从发行资产安装、启用 bundle；
- 新建任务选择 **TavernWeave X DSH** preset 并真实执行一个 TW 任务；
- 禁用/卸载后确认注册项清理干净；
- Linux/WSL 路径与 bash 分支；
- 真实 SillyTavern 与模型效果（与安装验收分开，不得合并声明）。
