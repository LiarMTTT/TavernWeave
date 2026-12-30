# Changelog

## TavernWeaveX无限月读 3.3.3 · 适配 DSH 0.4，修复神之手文件操作和 MVU 首楼误报 · 2026-12-30

本版保留 24 个 Skill。[下载 v3.3.3 发行包与校验文件](https://github.com/LiarMTTT/TavernWeave/releases/tag/v3.3.3) · [DSH 插件 npm 包](https://www.npmjs.com/package/liarmttt-tavernweave-dsh/v/3.3.3)

- **DSH 0.4 兼容性**（[#16](https://github.com/LiarMTTT/TavernWeave/issues/16)）。修复版本限制导致整个插件被跳过的问题。神之手使用新版 WebServer 已验证的所有者身份，解决登录后工作区、角色卡、项目、世界书和 MVU 接口仍返回 503 的问题。旧版继续调用原认证接口。
- **空白会话入口**。DSH 隐藏会话头时，神之手和轮盘开关显示在 Soul 旁。隐藏轮盘或使用窄窗口时也能打开面板。
- **MVU 首楼变量**（采纳 [#15](https://github.com/LiarMTTT/TavernWeave/pull/15) 的部分修复）。首次导入主世界书较慢或初始化事件早于变量写入时，运行时会等待并复查，避免提前提示变量缺失。切换会话后，过期提示不会触发旧会话重试。变量仍由 MVU 原生逻辑初始化和写入。
- **升级**。DSH 用户更新到 `liarmttt-tavernweave-dsh@3.3.3` 或安装同版 TGZ，启用后新建任务并选择 **TavernWeave X DSH**。已有制卡工程如需带上 MVU 修复，运行 `tw_card.py update-kit <工程目录> mvu-runtime` 后重新导出。
- **验证范围**。在 Windows 上用 DSH Web `0.4.0-rc.2` 和 `0.4.1-alpha.1` 验证本次适配的预设切换、24 个技能、神之手面板与文件读写。[复测记录](host-adapters/dsh/runtime-acceptance.md)列出实测范围。未做 Desktop 0.4、真实模型轮次或 SillyTavern 实机验收。

## TavernWeaveX无限月读 3.3.2 · MVU 运行时解除云端版本锁定、首楼弹窗与切卡残留修复 · 2026-12-24

> 24 个 Skill 的名称和数量均未变。本版在 3.3.0 / 3.3.1 基础上正式发布 `mvu-runtime` 完整修复，并将 `MagVarUpdate` 与 `mvu_zod.js` 改为默认双镜像（国内 `testingcf.jsdelivr.net` 优先、国外 `cdn.jsdelivr.net` 自动回退）云端加载最新版，不再锁死旧 commit 版本，版本号升至 3.3.2。[下载 v3.3.2 正式版及校验文件](https://github.com/LiarMTTT/TavernWeave/releases/tag/v3.3.2)。

- **解除 MVU 与 Zod 适配器云端版本锁定**：[`mvu-runtime/runtime.js`](skills/sillytavern-card-pipeline/assets/kits/mvu-runtime/runtime.js) 取消对旧 commit（`MagVarUpdate@571f5d64`、`tavern_resource@a796a5da`）的硬编码锁定，改为通过 `testingcf.jsdelivr.net`（国内主镜像）与 `cdn.jsdelivr.net`（国外备用镜像）默认拉取云端最新 `/gh/MagicalAstrogy/MagVarUpdate/artifact/bundle.js` 与 `/gh/StageDog/tavern_resource/dist/util/mvu_zod.js`，同步保留离线复用与子依赖镜像重写。
- **合并并正式发布 3.3.1 的时序与生命周期修复**：包含 3 秒首楼宽限探测（跳过空欢迎页、15 秒可自动淡出提示）、`VARIABLE_INITIALIZED` 先发后落盘延迟复核（兼容单/双 `i` 事件名及 `MESSAGE_SWIPED` / `MESSAGE_IFRAME_RENDER_ENDED`），以及 `pagehide` 同步清理本卡启动的 `window.parent.Mvu` 与 `th_unique_check` / 群聊注册锁（绝不误删玩家全局 MVU）。
- **已有卡片工程升级方式**：此前用 TW 导出的 MVU 角色卡工程，更新后运行 `tw_card.py update-kit <工程目录> mvu-runtime` 并重新导出即可生效（或用 `tw_card.py export-item <工程目录> --script "MVU · 变量运行时"` 导单脚本热替换）。
- **验收边界**：本机离线校验覆盖 `validate-release.ps1`、双语核验、DSH/Antigravity 打包自检与全量 Node/Python 回归单测（含未锁版本双镜像路径断言与 5 项真实落盘/切卡回归测试）；真实 SillyTavern 实例与跨宿主新会话加载仍保持独立实机验收门。

## TavernWeaveX无限月读 3.3.1 · 修复 MVU 首楼变量误报弹窗与切卡僵尸实例清理 · 2026-12-24（未发 Release，由 3.3.2 替代）

> 24 个 Skill 的名称和数量均未变。本版已提交并打 `v3.3.1` 标签，随后因发现 `runtime.js` 仍锁定旧版 MVU commit 未发布 GitHub Release，直接由 **3.3.2** 合并解锁后正式发布。

- **消除冷启动与开新聊天抢跑误报**：[`mvu-runtime/runtime.js`](skills/sillytavern-card-pipeline/assets/kits/mvu-runtime/runtime.js) 不再在 `Mvu` 挂载或 `CHAT_CHANGED` 瞬间 0ms 立即弹出常驻（`timeOut: 0`）警告，改为在 3 秒宽限期内静默探测并在跳过空欢迎页后才按世界书绑定情况给出可自动淡出（15 秒）且可点击复查的准确提示。
- **修复 `VARIABLE_INITIALIZED` 先发后落盘时序错位**：针对 `MagVarUpdate@571f5d64` 在 `setChatMessages` 写入第 0 楼之前即触发初始化事件的真实时序，改为绝不在事件回调瞬间同步报错，立即清掉已确认有效载荷的提示并在落盘后延迟复核（同时兼容单/双 `i` 初始化事件名，并补充监听 `MESSAGE_SWIPED` 与 `MESSAGE_IFRAME_RENDER_ENDED`）。
- **同步清理切卡僵尸 `host.Mvu` 与注册锁**：记录由当前卡片脚本启动的 `Mvu` 实例归属，在 `pagehide` 时同步清理本卡挂载的 `window.parent.Mvu` 与 `th_unique_check.MVU变量框架` 登记项（使用跨 iframe 安全的 duck-typing，绝不误删玩家预装的全局 MVU），并在旧窗口异常死亡或群聊卸载时正确回收注册锁，避免重开卡片或群聊反复报错。
- **回归测试与验收边界**：在 [`tests/card-runtime-v2.test.mjs`](tests/card-runtime-v2.test.mjs) 新增 5 项覆盖真实落盘顺序、延迟清弹窗、同步 `pagehide` 回收、死窗口兜底与空欢迎页的离线回归单测，并同步更新全宿主发行清单与奶人教程站（缓存 `v64`）；此前已导出的老卡片工程需运行 `tw_card.py update-kit <工程目录> mvu-runtime` 并重新导出。真实 SillyTavern 实例与跨宿主新会话加载仍保持独立实机验收门。

## TavernWeaveX无限月读 3.3.0 · 交互地图、OCE 电脑诊断台与工程指南更新 · 2026-12-15

- 同步 [OCE 0.6.0 电脑诊断台](skills/sillytavern-runtime-debug/references/oce-lan-pin-debug.md)。日常统计显示实时性能和手动发送的楼层体检。高级调试接收获准的日志、画面、布局和开关对比。两种功能共用窗口，切换需重新配对。Agent 可读取日常快照和窗口导出物。保留命令行联调，客户端自查增加诊断台文件检查。
- 合并此前尚未发布的工程知识更新。新增第 24 个技能 [tw-25d-map-builder](skills/tw-25d-map-builder/SKILL.md)，在制卡、沙盒、客户端入口和新人教程中加入地图工作流。[下载 v3.3.0 正式版及校验文件](https://github.com/LiarMTTT/TavernWeave/releases/tag/v3.3.0)。
- 地图出图首选 Gemini Nano Banana 3。Gemini 原图保留，用户指定的 GPT Image 样图可用 [gpt-image-restore](https://github.com/hehee9/gpt-image-restore) 在本地轻度去噪。增加高俯视比例检查、时段对位、24 小时光照、建筑抠图与遮挡补绘、按透明轮廓选中浮起及逐栋室内差分流程。无需安装超分模型。
- 写实与二次元手绘分别定样。按玩家能否找到路口、穿过门厅、上下楼并原路返回来核对地图。保留底图、建筑、时段和室内变化的关系，分开记录比例、对位偏差和人工观感。
- 新增按实际长宽计算的黑雾、近远视野、队友共享、近期轨迹和楼层头像坐标。地图选点不改变角色位置。提供版本隔离、退出清理和本地状态适配示例，默认不发送遥测。
- 修正导入工具的空清单误报、半透明边缘漏检、拼图误选原片、脚本载入顺序和角色卡回读等问题。示例编译器只处理局部地图，正式角色卡仍走现有制卡管线。

- [复核索引](skills/consult-tavernweave-library/references/engineering-review.json)记录 31 册正式指南各自核对的结论和出处。修订 19 册及 MVU 变量闭环 Wiki。原始快照、路由规则、专题复核分别记录日期。检索同层前端、独立前端时可命中 C5、C6，C8 仍需显式选择。
- TW 3.x 新卡示例按随包制卡工具装配。对照 ST 1.19.1、酒馆助手 4.13.0、4.8.19 和数据库插件的固定版本，修正事件清理、格式化钩子、SQL 就绪条件、群聊和切页行为。更新 Claude 型号状态、预填限制和 Google SDK 示例。
- [各客户端适配与检查方法](docs/client-compatibility.md)涵盖 Codex / dots、Claude Code、ZCode、Antigravity 及 DeepSeek Harness。新增只读版本核对。Codex 发行脚本生成两种清单，Claude 输入事件增加异常处理，ZCode 改用对应版本的 GitHub 来源，Antigravity 修正安装检测，DSH 增加配置切换回归。
- 自动检查分别覆盖文档重放、插件文件、示例和离线客户端行为。新任务加载、真实酒馆、设备交互和模型效果仍需分别验证。

## TavernWeaveX无限月读 3.1.3 · Antigravity 2.40+ 智能体预设完整工具链修复 - 2026-12-14

> 23 个 Skill 的名称和数量均未变。本版在 3.1.2 基础上修复 Antigravity（AGY 2.40+）中手动选择 `tavernweave` 智能体预设时因省略 `tools` 白名单而退化为只读会话的问题，版本号由 3.1.2 升至 3.1.3。发行资产见 [v3.1.3 正式发布页](https://github.com/LiarMTTT/TavernWeave/releases/tag/v3.1.3)。

- **修复 AGY 2.40+ `tavernweave` 智能体预设工具链缺失（告别只读会话）**：AGY 2.40+ 对省略 `tools` 的自定义 `agents/*.md` 仅授予极小的默认只读工具集（缺失 `write_file`、`edit_file`、`run_command`、`invoke_subagent` 等）。本版在 `host-adapters/antigravity/tavernweave.zh-CN.md` 与 `host-adapters/antigravity/tavernweave.md` 中显式补齐 AGY 2.x 完整原生工具白名单（`read_file`、`write_file`、`edit_file`、`run_command`、`manage_task`、`search_web`、`ask_question`、`update_focus`、`update_steps`、`invoke_subagent`、`define_subagent`、`manage_subagents`、`send_message`、`run_workflow`、`schedule`、`call_mcp_tool`、`list_resources`、`read_resource`、`list_plugin_accounts`、`search_marketplace`、`generate_image`），保留 `inheritMcp: true` 与 `inheritCustomizations: true`。
- **适配文档与防退化单测加固**：更新 `host-adapters/antigravity/README.md` 明确说明插件启用后默认主智能体已自动挂载常驻前门与 23 个 Skill、手动选 `tavernweave` 预设同样拥有完整读写/终端/子代理/MCP 工具链；更新 `tests/antigravity-plugin.test.mjs` 强制断言核心读写、终端、子代理与 MCP 工具均在白名单中显式声明，同时继续拦截旧版 `view_file` / `write_to_file` / Claude 工具名混入。
- **验收边界**：本机校验覆盖 `validate-release.ps1`、双语核验（`check-codex-locales.py`）、`test_plugin_packages.py`、Antigravity／Claude／DSH／Codex 插件测试、`agy plugin validate --strict`，以及本机 AGY 2.40 全局插件更新后的真实 `tavernweave` 子代理工具调用验证（教程 Q&A 静态编译由 GitHub Actions `Deploy newbie guide` 在推送后自动执行）；跨平台非 Windows 宿主、DSH Desktop 新包实机与真实 SillyTavern 内作品级人工验收仍保持独立门禁。

## TavernWeaveX无限月读 3.1.2 · ST-Overclocking Engine (OCE) 同网 6 位 PIN 实机联调、截图回传与性能发热 A/B 联动 - 2026-12-13

> 23 个 Skill 的名称和数量均未变。本版在 3.1.1 基础上为 `sillytavern-runtime-debug` 与 `sillytavern-rolecard-performance` 新增与酒馆性能优化扩展 `ST-Overclocking Engine`（`OCE` v0.5.0+）的同一 Wi-Fi / 局域网 6 位数字 PIN 码联调脚本、实机视口截图回传及开启前后性能与机身发热 A/B 对比链路，版本号由 3.1.1 升至 3.1.2。发行资产见 [v3.1.2 正式发布页](https://github.com/LiarMTTT/TavernWeave/releases/tag/v3.1.2)。

- **同 Wi-Fi 6 位数字 PIN 码实机联调桥（`oce-lan-bridge.mjs`）**：在 `skills/sillytavern-runtime-debug/scripts/oce-lan-bridge.mjs` 新增零外部依赖的电脑接收台（`serve` / `trigger` / `connect`），支持手机端（尤其是 **SillyDroid** 安卓一体包或移动端浏览器）**免装后端插件、免手输 IP**，仅凭 6 位数字 PIN 码在同一局域网内配对，自动回传脱敏运行日志（`latest-telemetry.json`）、免系统录屏权限的实机视口 `.png` 截图与元素遮挡坐标表（`latest-screenshot.png` / `latest-layout-map.json`）。
- **OCE 开启前后性能与发热控制 A/B 自动监控**：联动 `sillytavern-rolecard-performance` 与 `sillytavern-runtime-debug`（中英双语同步），一键在目标设备上采集 **OCE 开启 vs 原版酒馆（OCE 关闭）** 的总 DOM 节点、驻留 `.mes` 楼层、存活 `<iframe>` 沙箱、滑动帧率、主线程长任务阻塞（TBT）、SillyDroid 安卓真实热状态（`thermalStatus`）与发热负载指数对比报告（`latest-ab-report.md` / `.json`）。
- **云酒馆适用边界明文标注**：在 CLI 输出、中英双语参考指南 `oce-lan-pin-debug.md` 与两个 Skill 入口明文声明 **6 位 PIN 码直连仅支持同一局域网 / 同一 Wi-Fi（或同机 `localhost`）**；云酒馆 / 公网部署暂不支持 PIN 直连配对（无公网穿透中继），统一走 OCE 面板导出的脱敏 `.json` 诊断包离线排查。
- **验收边界**：本机校验覆盖 `validate-release.ps1`、双语 `check-codex-locales.py`、`build-antigravity-plugin.mjs --check`、DSH 检查，以及本机真实 SillyTavern `v1.19.1`（500 楼存档 + Chrome 模拟 `412×915` SillyDroid 宿主）与 `oce-lan-bridge.mjs` 的 6 位 PIN 端到端截图及 A/B 报告回传实测；真实安卓手机硬件物理温升与跨路由器实机仍保持独立验收边界。

## TavernWeaveX无限月读 3.1.1 · 开源防重造轮子规范、ST-UniPhone 双向配套挂接与奶人教程全量沙盒预览 - 2026-12-08

> 23 个 Skill 的名称和数量均未变。本版在 3.1.0 基础上新增制卡与内嵌前端施工前先搜索现有开源扩展的主动核对要求，双向挂接开源配套酒馆扩展 `ST-UniPhone`，并在奶人教程页新增 UniPhone 引导与全量 29 APP 交互沙盒在线预览，版本号由 3.1.0 升至 3.1.1。发行资产见 [v3.1.1 正式发布页](https://github.com/LiarMTTT/TavernWeave/releases/tag/v3.1.1)。

- **施工前先搜索开源项目，避免重复造轮子**：更新 `sillytavern-embedded-ui` 与 `tavern-card-builder`（中英双语同步），要求在从零手写通用小手机、头像气泡、行动选项、暗骰面板或万能变量栏之前，先主动搜索现有开源 SillyTavern 扩展与社区项目做客观比选；仅在需要本卡专属主题界面时再手搓内嵌前端。
- **ST-UniPhone 双向配套挂接（完全可选开源）**：在 `README.md`、`docs/community-qa.md` 与上述两个 Skill 中补充同作者维护的可选开源配套扩展 [ST-UniPhone](https://github.com/LiarMTTT/ST-UniPhone) 与 [在线全量沙盒预览](https://liarmttt.github.io/ST-UniPhone/) 入口（明确与社区其他开源项目同等评估、绝不强绑或静默安装），并明文说明可随意改造与二创、欢迎提建议和参与开发；`ST-UniPhone` 侧同步挂回 TavernWeave 与奶人教程入口并发布独立 `gh-pages` 全量 29 APP 沙盒。
- **奶人教程页升级（`TW.3.1` 引导 + 页内全量沙盒预览）**：在 `docs/newbie-guide/` 新增 `TW.3.1` 小节，提供 UniPhone 使用引导、复制安装地址、开源自由改造说明，以及按需点击加载的页内全量 29 APP 交互沙盒预览与大窗切换，并同步重编译 Q&A 网页及静态资源缓存号（`v=60`）。
- **验收边界**：本机离线测试覆盖 `validate-release.ps1`、双语核验、`build-guide-qa.py --check`、`tests/newbie-guide-navigation.test.mjs`、DSH 与 Antigravity 打包自检；真实 SillyTavern 内 ST-UniPhone 注入表现与 DSH Desktop 实机验收仍需在对应真机环境中独立复核。

## TavernWeaveX无限月读 3.1.0 · DSH 运行时热切换开关、Claude Code Soul 单行展开与 Python 3.9 兼容修复 - 2026-12-07

> 23 个 Skill 的名称和数量均未变。本版合并 PR #12（DSH 插件运行时热切换开关）与 PR #14（Claude Code Soul 切换单行展开），并修复 `outline.py` 在 Python 3.9 下的兼容问题，版本号由 3.0.0 升至 3.1.0。发行资产见 [v3.1.0 正式发布页](https://github.com/LiarMTTT/TavernWeave/releases/tag/v3.1.0)。

- **DSH 插件运行时热切换开关（合并 PR #12 并加固）**：在 DSH「设置 → TavernWeave」新增三个 `volatile` 运行时开关——`enabled`（总开关，关闭后停用技能目录、前门注入、面板四席位，所有 `/godhand/*` 路由统一回 `503`）、`injectSkills`（控制 23 个 Skill 是否进入技能目录，通过 `control.invalidate()` 即时清缓存）与 `injectFrontDoor`（控制前门系统提示是否注入，通过函数 `text` 动态求值），修改即时生效且不重挂插件。合并时同步移除临时落盘调试日志（`~/.dsh/tavernweave-dsh.log`），将 `@deepseek-ai/schemastery` 改为 ESM 容错动态加载以兼容零依赖源码测试，并补齐 `tests/dsh-plugin.test.mjs` 与 `tests/dsh-client-controls.test.mjs` 开关契约单测。
- **Claude Code Soul 切换单行横向展开（合并 PR #14）**：[hooks/soul-switch.tsx](hooks/soul-switch.tsx) 改为在开关右侧同一行展开五个模式按钮（空间不足时自动换行），收起/展开箭头对应 `▸` / `◂`，修复桌面端按压底色遮挡「阿瞳」按钮的问题；仍只填入输入框而不替用户发送。
- **Python 3.9 兼容修复**：将 `skills/worldbook-design-and-writing/scripts/outline.py` 与 `skills/sillytavern-card-pipeline/assets/outline/outline.py` 的 `path.parents[:6]` 改为 `tuple(path.parents)[:6]`，修复 Python 3.9 下 `Path.parents` 不支持切片导致的 CI `card-tools (3.9)` 失败。
- **验收边界**：本机离线测试覆盖 `validate-release.ps1`、DSH 开关 mock 上下文与客户端契约测试、Claude 插件测试、双语检查与四套 v3.1.0 发行 ZIP 解包烟测；真实 DSH Desktop 实机热切表现依原 PR #12 作者自测记录，本机未另跑 DSH Desktop / Claude Code 桌面端实机，DSH 历史完整实机验收记录仍对应 2.1.0 包。

## TavernWeaveX无限月读 3.0.0 · 双语制卡工作流、卡片工程管线与全宿主加固 - 2026-12-06

> 23 个 Skill 的名称和数量均未变。本版合并中英双语（`zh-CN` / `en`）制卡工作流、全新的 `tw_card.py` 卡片工程与离线 MVU 套件管线、Antigravity 双语原生发行包及跨宿主加固改动，版本号由 2.4.0 升至 3.0.0。发行资产在正式发布后见 [v3.0.0 发布页](https://github.com/LiarMTTT/TavernWeave/releases/tag/v3.0.0)。

- **中英双语制卡与多语言分发体系**：新增 `locales/zh-CN/` 与 `locales/en/` 语言包及 `locales/reviewed-sources.json` 审核修订台账，默认对全新独立安装提供简体中文（`zh-CN`），保留英文（`en`）切换与旧版无记录英文目录升级保语策略；`scripts/sync-guidance.mjs` 同步覆盖根前门与中英双语前门；语言覆盖层强制限定纯文档/元数据白名单（禁止覆盖可执行代码）。
- **`tw_card.py` 卡片工程管线与离线固化 MVU 套件**：在 `sillytavern-card-pipeline` 中提供完整的 `init` / `inspect` / `unpack` / `unlock` / `add-kit` / `greeting` / `worldbook` / `regex` / `script` / `export` / `export-item` 工程链路，内置 `mvu-runtime`、`mvu-regex`、`mvu-fold`、`mvu-hide` 与 `mvu-worldbook` 套件，支持 V2/V3 卡片导出（V3 PNG 同时保留 `chara` 兼容视图与 `ccv3`）、互斥展示套件检查（`mvu-fold` / `mvu-hide`）、防 CommonMark 跳出折叠正则、单件安全原子导出（默认拒绝静默覆盖，需显式 `--force`）以及 `mvu-runtime` 重试清理、群聊上下文与冷启动警告自动清除。
- **世界书与角色卡教学流程升级**：精简并重构 `tavern-card-builder` 与 `worldbook-design-and-writing` 工作流，新增 `outline.py` 大纲生成工具与三档规模教学拆解示例（街角花店、《春物》、《斗罗大陆 1》）；通过 `guide-corrections.json` 明确区分旧 `ST-B1` 文档快照与当前锁定 `MagVarUpdate@571f5d64` 四操作集（`replace` / `delta` / `insert` / `remove`，禁用 `move`）；为 `ST-A5` 补充显式按需路由入口而不污染默认路由。
- **全宿主插件包与持久化加固**：
  - **Antigravity（AGY）**：`scripts/build-antigravity-plugin.mjs` 与 `scripts/build-plugin-packages.py` 均产出中英双语原生包（`TavernWeave-Antigravity-v3.0.0.zip` 与 `-en-` 版），同步刷新英文版 Library 快照哈希、`build-receipt.json` 及 `agy plugin validate --strict` 校验；`--host antigravity` 省略 `--scope-root`/`--target` 的自动探测严格限定在只读 `check`，所有预览与写入变更均要求显式核实的绝对路径。
  - **Claude Code / ZCode / Codex / PowerShell**：`TavernWeave-Claude-ZCode-v3.0.0.zip` 完整保留 `locales/` 与 `scripts/install-codex-skills.py`；PowerShell 安装/核验/前门脚本增加跳过 Windows Store 占位符的 Python 3.9+ 自动解析、OneDrive 云文件重解析点兼容与 CRLF 安全版本标记处理。
  - **CI 与发布门禁**：`.github/workflows/validate.yml` 增加最小权限 `permissions: contents: read`、4 套发行 ZIP 解包烟测（含双语 AGY 库校验与 Claude-ZCode 载荷检查）、Windows `PYTHONUTF8` 与新增测试集；`validate-release.ps1` 增加 AGY 校验、子进程退出码检查及 `source-review.json` 语料指纹与全案 `pass` 强校验。
- **专项 Skill 减负收尾**：退役跨 7 个技能的 23 个非酒馆中间 JSON/YAML 合规校验脚本后，同步完成 `sillytavern-component-update`、`sillytavern-database-rolecards`、`sillytavern-media-live2d-runtime` 三个专项 Skill `references/` 参考文档的去旧参数对齐（单件热导统一收敛至 `tw_card.py export-item`，多表建模统一以 `scripts/schema.js` + `[InitVar]` + `state-cases.json` 为单源，媒体与 Live2D 直接按脚本/UI 生命周期契约管理），并清理 14 个不再被引用的孤立旧夹具。
- **验收边界**：本版发布前校验覆盖本地离线单测、发行包四 ZIP 解包烟测、AGY CLI 校验与书面合同复核；真实 SillyTavern 实例（`MagVarUpdate@571f5d64` 实聊与热导入）、真实 Codex / Claude Code / DSH / Antigravity 新会话宿主加载、非 Windows 平台实机与人工最终验收（`driver-accepted`）均保持独立门禁，未由自动化校验替代。DSH 历史实机验收记录仍对应 2.1.0 包。

## TavernWeaveX无限月读 2.4.0 · Antigravity 原生适配 - 2026-11-04

> 23 个 Skill 的名称和数量均未变。新增宿主适配属功能新增，版本号由 2.3.6 升至 2.4.0。发行资产见 [v2.4.0 正式发布页](https://github.com/LiarMTTT/TavernWeave/releases/tag/v2.4.0)。

- 新增 **Antigravity（AGY）原生适配**：`host-adapters/antigravity/` 提供宿主插件模板、指令文件与安装说明；`scripts/build-antigravity-plugin.mjs` 从源码生成独立 AGY 插件清单，运行期只装载平台生成的 `rules/GEMINI.md` 与 AGY 宿主指令文件。
- AGY 打包隔离：复用 23 个共享 Skill 的源字节，Codex／Claude 专属组件（hooks、agents、marketplace）不进入 AGY 包；构建不覆盖已存在的包，也不跟随链接输出。
- 新增 AGY 持久化适配：`skills/consult-tavernweave-library/scripts/antigravity-instructions.cjs` 将四档引导偏好写入 AGY 的累计型全局指令文件（`AGENTS.md`、`GEMINI.md`、`config/AGENTS.md`、`config/GEMINI.md`），保留原有字节、备份与授权校验；AGY 不做 Codex 式阴影覆盖，发现第二个受管来源时拒绝写入。
- 修复多宿主版本一致性：Codex、Claude 插件清单和 marketplace 当前描述对齐安装主清单；DSH 测试改为核对已提交 `package.json` 与安装主清单的实际版本，移除写死的 2.3.5；保留合同、前门和宿主映射之间的一致性断言。
- CI 新增 Linux 侧检查：`build-antigravity-plugin.mjs --check`、AGY 插件与持久化测试，以及引导偏好与精修策略测试。
- 发布前本机校验（Windows，2026-11-04 实跑）：`validate-release.ps1` 通过（23 个 Skill、615 个文本文件）；`build-dsh-plugin.mjs --check` 与 `build-antigravity-plugin.mjs --check` 通过（version 2.4.0、23 个 Skill、扫描 482 个文件）；AGY 插件 2 项、AGY 持久化 9 项、DSH 插件 5 项、Codex 分发 1 项、引导偏好 17 项、精修策略 18 项，共 52 项 node 测试全部通过。
- 验收边界：AGY 侧证据来自本机隔离夹具的插件构建、安装与新会话读回（AGY CLI 1.4.5／App 2.28.2），不等于真实个人设置下的全局规则自动注入；真实个人设置、全局安装、独立 IDE 表面、非 Windows 环境、真实 SillyTavern 与人类验收仍未测试，`hostLoading` 仍为 `not-verified`。DSH 运行时验收证据仍以 2.1.0 包为准。详见 `host-adapters/antigravity/README.md` 与 `validation-20261104.json`。
- 教程站 `docs/newbie-guide/` 仍停留在 2.3.0（缓存 v59），本次未同步。
- 发布路径：npm 2.3.6 此前通过手动触发的发布流程上线，仓库未打对应 tag；自本版起恢复 tag 与 Release 对齐的发布路径。

## TavernWeaveX无限月读 2.3.6 · npm 渠道发布修复 - 2026-10-31

> 内容与 2.3.5 相同，23 个 Skill 的名称与数量均未变。本版仅重编版本号以便通过 npm 渠道发布：npm 上 2.3.5 的暂存记录已无法批准或撤销，会永久占用该版本号。

- DSH 插件清单 `host-adapters/dsh/plugin/package.json` 进入版本控制，含 `dsh.bundle` 声明，供插件市场校验读取。
- 构建脚本在打包前同步清单版本，并断言清单私有标记、包名与 `dsh.bundle.patch`。
- `npm pack --json` 的输出解析改为容错，兼容 CI 上较新的 npm 会在 JSON 前后附加提示行。
- 新增 `.github/workflows/publish-npm.yml`：以 OIDC 信任发布（trusted publishing），不再依赖 token 或动态码。

## TavernWeaveX无限月读 2.3.5 · 合并 2.3.1 源码升级 - 2026-10-21

> 发行资产见 [v2.3.5 正式发布页](https://github.com/LiarMTTT/TavernWeave/releases/tag/v2.3.5)。23 个 Skill 的名称与数量均未变；DSH 运行时门禁仍以 2.1.0 包为准。

- 合并 2.3.1 的源码升级补丁：中文自然表达规则重写并补六个通用改写示例（去八股），精简变量与模型输入，突出前端特色；修正独立安装的资源路径、宿主指令识别和无终端回退，新增 Codex 技能安装器与分发测试。
- DSH 客户端面板新增 Skill 轮盘显示/隐藏开关，开关状态保存在本机；隐藏或恢复轮盘不改变 Skill 内容与聊天记录。
- DSH 预设摘要改为“23 个角色卡工程 Skill、Host Front Door 与精简工具组合”，让安装后选择 preset 时更容易看清包内能力和工具边界。
- 23 个 Skill 的名称和数量不变；2.3.1 合并涉及的 7 个 Skill 内容有更新。Claude Code 插件、DSH 插件、云端续接与神之手客户端面板继续保留，面板新增轮盘开关。
- 安装清单、两套插件清单、marketplace 描述、Host Front Door 标记、宿主映射和 DSH 合同同步为 2.3.5；正式构建生成 `TavernWeave-DSH-v2.3.5.tgz` 与 `.zip`、Codex／Claude-ZCode 插件 ZIP、ZCode 市场清单和 `SHA256SUMS.txt`。
- 本版未进行新的真实运行时验收（Windows、真实模型、DSH Desktop）；DSH 运行时门禁仍以 2.1.0 包为准。
- 本轮改写涉及的 7 个 Skill（consult-tavernweave-library、orchestrate-project-blueprint、reflect-on-vibe-code-growth、rewrite-natural-prose、sillytavern-embedded-ui、sillytavern-runtime-debug、tavern-card-builder）未做模型 replay 重放：按项目既有做法改为逐案书面源合同复核（43 条正向案例），复核范围、前后指纹与“未做模型试跑”边界写入 `tests/replay/results.json` 的 `releaseDeltaReviews`；指纹只在复核后刷新，不冒充重测。


## TavernWeaveX无限月读 2.3.0 · DSH 客户端面板内置 - 2026-10-19

> 发行资产见 [v2.3.0 正式发布页](https://github.com/LiarMTTT/TavernWeave/releases/tag/v2.3.0)；教程站同步到 2.3.0（缓存 v59）。23 个 Skill 的名称、正文和数量均未改。DSH 运行时验收仍以 2.1.0 包为准。

- **DSH 插件包现在自带神之手客户端面板**：Skill 轮盘、完整浮窗、世界书、前端设计＆动效数据库、项目/卡管理；一次安装，不再单独装第二个 UI 包。
- 统一 `.claude-plugin`、`.codex-plugin`、安装清单、Host Front Door 标记、宿主映射、DSH 插件合同、README、统一插件指南、社区问答与教程的当前版本为 2.3.0；`skillCount` 仍为 23。
- 按 2.3.0 统一发布包命名，并生成可安装的本地 DSH 插件包 `dist/dsh/TavernWeave-DSH-v2.3.0.tgz`（另附 `.zip`）；Codex 与 Claude／ZCode 插件 ZIP、ZCode 市场清单和 `SHA256SUMS.txt` 在正式发布构建时从提交后的源码生成。历史 2.2.0 及更早的更新记录和发布链接保留。
- 自动检查覆盖 `validate-release.ps1`、`build-dsh-plugin.mjs --check`、DSH 插件包本地构建与插件打包离线测试；已做隔离 DSH 客户端加载检查，未进行新的 DSH Desktop 实机验收、Linux／WSL、真实 SillyTavern 或驾驶员验收。

## TavernWeaveX无限月读 2.2.0 · Claude Code 插件适配 - 2026-10-18

> 发行资产见 [v2.2.0 正式发布页](https://github.com/LiarMTTT/TavernWeave/releases/tag/v2.2.0)；教程站同步到 2.2.0（缓存 v58）。DSH 运行时验收仍以 2.1.0 包为准，本版 DSH 包只改了前门版本标记。


- Claude Code 插件补齐与 DSH 插件包对应的两项能力：`hooks/hooks.json` + `hooks/session-start-front-door.mjs` 在会话开始时注入 Host Front Door；`agents/tavernweave.md` 提供与 `TavernWeave X DSH` preset 对应的 `tavernweave` agent（精简工具集）。
- 去重：本会话会加载的 `CLAUDE.md`（配置目录、当前目录各级的 `CLAUDE.md` / `.claude/CLAUDE.md` / `CLAUDE.local.md`）已有受控区块时，文件区块优先，hook 不注入；版本不同只加一句提示。`TAVERNWEAVE_FRONT_DOOR=off` 可关闭注入。`manage-host-front-door.ps1` 的 Claude 回执同步说明二者只需保留一处。
- 安装清单新增 `claudePlugin`，宿主映射为 Claude 记录 hook 机制、去重规则与 agent 名；打包脚本只把 `hooks/`、`agents/` 放进 Claude／ZCode 包，Codex 包不含。新增 `tests/claude-plugin.test.mjs` 与打包测试用例。Claude Code 新会话中的实际注入与 agent 启动尚未实机验收。
- Claude Code 插件新增 Soul 模式切换（`hooks/soul-switch.tsx`，经 `hooks/hooks.json` 的 `modules` 加载）：输入框上方一行显示当前 Soul，展开后选模式只把 Host Front Door 指令填进输入框，由用户发送；显示依据是用户实际发出的指令。Claude Code 侧只保留这一项界面，神之手侧栏、Skill 列表与世界书面板不做适配。已在 Claude Code 2.1.299 确认命令 hook 与函数 hook 模块可同在一个 `hooks.json`；更早版本未验证。

## TavernWeaveX无限月读 2.1.0 · DSH 插件正式适配 - 2026-10-18

- 新增 **TavernWeave X DSH** 插件包（`liarmttt-tavernweave-dsh`）：bundle patch 安装 `tavernweave` preset；包内携带 23 个 Skill 与 Host Front Door，Skill 以带资源目录的 provider 注册，前门以 system prompt section 注入；安装、升级、卸载均走 DSH 插件机制。
- 新增 `scripts/build-dsh-plugin.mjs` 生成 `TavernWeave-DSH-v2.1.0.tgz/.zip`；新增 `host-adapters/dsh/dsh-plugin-contract.json` 与 `tests/dsh-plugin.test.mjs`，覆盖包结构、23 Skill 目录、Front Door、preset、契约一致性与构建校验。
- 移除旧 TW Lite 离线预设、`tw-lite-contract.json` 与 `dsh-preview` 测试；宿主映射与安装清单改为 DSH 插件包声明（`dshPlugin`），`validate-release` / 打包校验同步改为检查插件包来源。
- 隐私：把 tree 内残留的个人角色卡与工作区名称统一替换为中性代号（示例学园 / 示例工程A / 卡 A–D 等），并清除云盘同步目录尾巴；快照生成器在复制前执行同一映射，并以硬错误拒绝私名回流。
- 校验：`validate-release.ps1` 与 `validate-library.mjs` 增加私名 denylist（ASCII `\uXXXX` 转义，避免自命中）；快照清单 hash、picker 资产与 replay 指纹随内容修正刷新。
- 隐私：移除内部执行计划与设计记录，脱敏 5 册指南中的 15 处本机路径与 2 处 replay 证据路径；维护者已于 2026-10-18 完成历史重写、tag 重建与远端 force-push（含旧分支清理）。
- 校验：私密路径与邮箱检测支持正反斜杠及 JSON 转义形态；`validate-release.ps1` 兼容 Windows PowerShell 5.1，CI 增加 5.1 验证步骤。
- 指南勘误：修正 B2 的 15 处 STScript 命令签名、E5 的 `WorldbookEntry` 字段、B1 的 MVU 公开事件表、A5 的控制流宏状态；全部写入 `guide-corrections.json` 可重放修订。
- Skill：两段共享注入块改为生成+校验（24 文件 / 47 块），压缩约 29% 并移除宿主品牌词；命令示例统一 `<skill-root>/scripts/` 契约；4 条 description 去宿主词；明确 Soul / 蓝图 / 代码审查的路由归属。
- replay：以书面源合同复核确认 182 条既有案例在修改后仍相容，并新增 2 条路由归属案例（86→88 正向）；未进行模型试跑或真实宿主验收。
- DSH Desktop `0.2.1-rc.2` 实机验收通过：插件页（TW 图标、无元信息错误）、新任务选择 `TavernWeave X DSH` preset、23 个 Skill 目录、Host Front Door、`开启soul模式` 进入阿瞳 Soul，以及完全权限下的终端命令；SDK 运行层另行验证 Skill 加载与 Front Door 引用。已知 OneDrive reparse-point 工作区在 workspace-write 下需切完全权限或换普通目录。
- 版本号、安装清单、宿主入口、教程页（缓存 v57）与 2.1.0 Release 资产同步；Codex／Claude 包保持原样，旧 TW Lite 预设不提供兼容层。

## TavernWeaveX无限月读 2.0.0 · 世界书与双任务正式版 - 2026-10-16

- 新增 `worldbook-design-and-writing` 独立入口；迁移已有世界书知识边界、正文与通用配置方法，builder 保留整卡、世界构建及专职交接。
- 补齐按使用场景选择原生、条件输出、显式读取或局部混合的例子，以及名称/状态、版本核验、去重预算和隔离运行验证合同。
- 共用沟通加入主动厘清，提示规格与非世界书玩法/地图/事件案例接到原有蓝图和创作权威；已有自然表达及技术能力保留。
- A0 按用户批准改为复用明确上下文，仅问关键缺项或冲突；原始来源哈希保留，本地修订可随快照刷新重放。
- 梳理 23 个 Skill 的自有指导与参考，按需要改写生硬说明；教学例统一为榆冠王国的石渡，补足制度与场景依据，删除重复兜底，保留条件、未知与未测边界。
- 两项另获用户批准的 CoT 纠错：无战斗仅跳过战斗判断；角色心理、约定结算结果与简短依据仍可输出，文风不再被写成展示完整内部推理的例外。另修主体笔误，并通过原更正机制移除 A0 无依据的时长及返工比例。
- 澄清核心组件“开场白”可用正文、开场白前端或两者结合实现；可用的前端开场不必另配纯文本版本。展示页与配置向导按各自功能验收，保留真实载体、起始条件、按钮行为及模型可见内容检查，不据此限制后续前端。
- 修复蓝图 Skill 描述中的 YAML 引用格式；补齐世界书 6 个正向与 6 个对抗案例，并逐案复核既有 170 条有效书面答复。原答复、首评缺项与修订记录保留；书面证据不替代真实宿主运行。
- 插件、安装清单、宿主入口和当前文档统一为 2.0.0、23 个 Skill，教程缓存 v56；沿用 Codex／dots 共用插件及原有安装身份。
- 提供完整源码包、Codex／dots 共用插件、Claude／ZCode 插件、ZCode 市场清单及 SHA-256 校验文件。改动来源、合入过程和验证边界见[升级说明](docs/dual-task-upgrade.md)；正式发行与客户端加载、dots 长任务和真实酒馆验收分别记录。


## TavernWeaveX无限月读 1.9.1 · 统一插件正式版 - 2026-10-13

- 将 Codex 与 dots 收敛为同一个 skills-only 插件包，主要面向有插件权限的 dots 云端长任务；保留 22 个 Skill、原名称和安装身份，不另开 cloud 版。
- 新增[统一插件使用指南](docs/plugin-guide.md)，说明获取、启用、开工与长任务续接；区分 Release ZIP、账户导入和公开插件目录。
- 云端调度、终端工具和持久状态由实际宿主提供；本机全局 Front Door 为可选增强，本地安装不会自动同步 dots。
- README、教程当前版本、下载入口和缓存 v55 同步；v1.9.0 正式版与历史深链接保留。

## TavernWeaveX无限月读 1.9.0 · 正式版 - 2026-10-13

- 把墨月创作方法融入现有 TW 分工：完整卡、独立提示词规则、世界观、变量与人物设计有各自入口，保留作者的原意和约束强度。
- 补充前端需求与设计研究、Awwwards 质量要求、自然表达及实测纠偏；沿用已有项目编排、Library、Soul 与进度画板。
- 修复错误 bindings 类型的诊断，以及 Windows 组件导出失败时的回退误判和残留漏报；外部替换文件继续受到保护。
- 22 个 Skill、机器安装名与仓库身份保持；正式版本、下载入口和教程缓存 v54 同步，rc.1、rc.2 及旧版本记录保留。
- 候选已由驾驶员验收并授权发布。自动检查和书面场景回放不代替安装后加载、真实酒馆及具体作品验收。

## TavernWeaveX无限月读 1.9.0-rc.2 · 本地修订候选 - 2026-10-13

- 修复 Windows 上组件导出失败时可能误留半成品的问题；保留外部替换文件，并明确报告无法清理的残留路径。
- 沿用 rc.1 的墨月融合、独立规则入口和字段绑定修复，22 个 Skill 与原安装身份保持。
- 当前为本地更新准备候选，尚未安装或发布；正式下载仍为 v1.8.0，历史候选记录保留。

## TavernWeaveX无限月读 1.9.0-rc.1 · 本地审阅候选 - 2026-10-13

- 保持 22 个 Skill 与原有安装身份，把墨月的制卡方法融入 TW：三类卡架构、世界书与世界观、变量设计、人物创作及实测纠偏各归原有负责能力。
- 补齐独立角色卡提示词规则的入口；保留规则原意和约束强度，正文或世界书条目按用户请求交付。
- 修复原版字段绑定检查对非数组 `bindings` 的诊断：返回结构化错误，正常输入的检查方式保持。
- 前端需求拆解与设计研究、Awwwards 质量要求、自然表达和卡片评审沿用已整合规范；保留前轮 23 项修复及 C3 缓存边界。
- 插件、安装清单与宿主模板同步候选版本，教程缓存为 v52。历史名称、旧版本记录与原有深链接保留。
- 这是本地审阅候选，未安装或发布。正式下载链接仍为已发布的 v1.8.0；本轮实际检查与回放结果随审阅包记录，宿主加载和真实酒馆验收另行确认。

## 1.8.0 项目进度与审核 - 2026-10-04

- 各项目自己的画板展示整体／模块实现与验收百分比、检查点和证据，保存想法、Bug、审核原话及处理历史。
- 总设计案定义范围与验收要求，NEXT 提供当前事实、风险和下一道门；同步先预览差异，绑定来源、证据、画板及反馈版本。
- 范围变动留新基线，旧计划冲突拒绝覆盖，阻断 Bug 保留复测缺口；支持旧项目实际文件名，保持 22 个 Skill。
- 教程与安装清单更新，缓存 v51，原章节及候选深链接保留；CI 使用运行机临时目录，不依赖本机 E 盘。
- 百分比不自动代替真实宿主、驾驶员或发布验收。候选阶段验证记录保留。


## 1.8.0-rc.1 项目进度与审核 · 本地候选 - 2026-10-04

- 升级既有项目编排能力，保持 22 个 Skill；在用户项目内建立整体／模块的实现与验收百分比、检查点、证据和独立反馈历史。
- 画板从总设计案定义的范围与 NEXT 记录的现状生成；来源同步先展示差异，绑定来源、画板、反馈及证据版本，变化后重新核对。
- 新想法、Bug 和审核意见经处理后由 Agent 维护项目文档；阻断 Bug 保留复测缺口，范围变化登记新基线，百分比不代替真实宿主、驾驶员或发布门。
- 支持旧项目实际来源路径、保存冲突与草稿恢复；教程缓存 v50。正式下载仍为 v1.7.0，候选尚未提交、封装、安装或发布。


## 1.7.0 - 2026-09-29

- 升级现有 sillytavern-embedded-ui，保持 22 个 Skill。提供按作品真实源码搭建前端沙盒的规范、项目适配合同和合成场景参考；由 Agent 在项目测试目录复用现有技术栈与预览入口。
- 沙盒是封装前可选的打磨方式，可直接跳过；支持单模块与多前端联合模拟，按本次确认范围核对完整模块、入口、窗口层级与宿主能力缺口。
- 测试数据先展示来源、目标聊天／楼层、字段差异和预计事件，明确确认后注入；确认绑定数据批次与状态版本，目标或状态变化后重新预览。各模块实际观察值与提交后状态分别对照。
- 手动 UI 调参规范涵盖滑条、精确输入、基线对照、复位、预设及参数导出；选择结果回落维护源码，移除临时覆盖后复测。
- 奶人教程第四章加入可选沙盒小节与提示词，保留原编号、深链接、95 道 QA 和混搭指南；同步 Library 路由、插件与安装清单。
- 作者在实际制卡中，通过封装前的沙盒打磨，减少了后续实机验收中的反复调整和 Bug；具体效果取决于项目与使用方式。沙盒结果与真实宿主、设备及驾驶员验收分别记录。

## 1.6.0 - 2026-09-13

- 新增第 22 个 Skill：作品资料库。小说、原作设定、同人材料、联网文字和实际看过的图片参考可按统一来源链整理，支持按人物或专题逐步建设。
- 默认交付可人工编辑的 Markdown 和可重建的 JSONL 索引，按需导出 SQLite；按原作/同人、改编版本和知情阶段检索，给二创提供可回查出处的资料包。
- 长任务先评估代表样本和实际/估算/不可见 token，再按批次和调用预算接续；保留失败重试用量、人工修改冲突、中断恢复和唯一落库者。
- 联网与看图使用实际宿主能力。图片默认保存参考信息与链接，后台执行取决于宿主；本地工具不代替模型精读或自动判断事实正确。
- 本地工具与隔离安装检查通过；真实作品 token 对照、宿主重新发现与驾驶员体验保留独立检查。升级清单为 22 个 Skill，实际客户端安装由用户安排。

## 1.5.0 - 2026-09-07

- 全部 21 个 Skill 与全局入口接入持续大白话、必要术语的上下文对照，以及所有挡位的必要/故障详细解释。
- 增加新人、入门、熟练、老手四档用户选择；独立偏好区块支持查询、预览和明确授权后的保存，保留升级与模式退出后的选择，不依据表现自动切档。
- 增加接手角色卡二创/续更入口，串联看懂原卡、保留项、首次修改、试用与再改一次；普通软件和首次体验使用同一引导基线。
- 更新教程与安装说明；文件匹配和实际客户端加载分别报告。Codex 有效全局文件解析支持非空 override，Claude 配置目录跟随其环境配置。
- 修正真实 Codex 安装中发现的两项兼容问题：识别基础版本一致的官方本地缓存后缀，仍严格校验版本与 Skill 内容；插件首页保留三个推荐开工入口，避免超出客户端上限后整组被忽略。
- 修正中文 Windows 默认控制台编码下的安装检查：挡位管理器使用标准 JSON 转义传递中文，避免旧代码页破坏结果；解析后的说明、挡位及路径保持原文。
- 持久偏好、前门升级与安装行为以隔离测试验证；真实客户端安装/加载、酒馆试用、驾驶员验收与发布继续单独留证。

## 1.4.0 - 2026-09-04

### 文本精修与模式管理

- 新增第 21 个原生 Skill“文本精修 · 去 AI 味与去八股”，提供轻润色、结构改写和深度重写，保留原意、人物声音、事实及技术结构。
- 支持单次、当前任务持续，以及分别经驾驶员同意的工作区／客户端持久模式；可查看状态、临时退出或移除指定持久规则。
- 持久规则管理器随 Skill 分发，支持实际规则文件预览、独立区块、变更检查、备份、幂等启停及文件回执。

### 全量与架构审查

- 新增全量审查、架构审查、全量架构审查入口，覆盖软件工程、角色卡和混合项目。
- 报告合并器兼容旧格式，保留覆盖缺口、排除理由、同路径冲突及全部发现；灵魂杀手的三条上限只作用于全量／架构报告摘要。
- 同步 21 项安装清单、Host Front Door、Library 路由、DSH 离线目录与教程。DSH 持久规则和真实宿主兼容性仍不作新增承诺。

### 奶人教程全文精修

- 精修功能地图与 00–45 教程正文，融入作者的见解与调侃，用具体操作讲清概念、Agent 分工，以及需要驾驶员验收的面与点。
- 新增驾驶员在场、无人值守和返回在场三组可复制提示词，延续“AI 高达、Skill＋Harness 操作系统、驾驶员”的教学视角。
- 补清 MVU 更新、Zod 结构校验、模型判断、脚本计算与运行调试的关系；同步目录和选型文案，保留技术代码、已确认样章与历史发布记录。

## 1.3.0 - 2026-08-18

### 完整 TavernWeave Library

- 将 AFV 已完成 243/243 路筛选的资料正式快照进同一个 TavernWeave Library：462 个设计条目、194 个动效条目、86 个概念条目、1,609 条蒸馏账本、86 份本地概念/Wiki 和 89 个自有技术沙盘。
- 243 份源筛选结果全部完成交叉核验：88 路可直接形成设计/动效候选，155 路只进入 Wiki/概念面；共 509 个新增候选与完成态 catalog 零漏项、零重复。公开包只保留聚合回执，不分发 AFV 收件箱 JSON、raw、A1、私有日志或凭据。
- `query-library.mjs` 增加完整 catalog 的确定性限量检索，按任务、资料域与关键词返回带分数的 `proposed` 候选；Agent 无需把 2,351 条目录一次性载入上下文。离线挑选页同步增加概念与蒸馏账本入口、完整来源链接和可移植沙盘路径。
- 快照清单升级为 schema v2，记录四份 AFV catalog 来源哈希、逐文件 SHA-256、筛选聚合、许可和排除边界；刷新时会拒绝计数漂移、重复 ID、缺失 Wiki/沙盘、私有绝对路径与收件箱文件进入分发包。

### 照镜子 · Vibe Code 成长历程

- 新增第 20 个原生 Skill `reflect-on-vibe-code-growth`。直接说“照镜子”“再次核验成长”“和上次履历比较”或“只要文字评估表单”，即可从当前可访问的 Codex、Chat、项目状态与交付证据重新评估完整 Vibe Code 能力网络。
- 能力网络覆盖决断、纠错与反应、学习、驾驶同步与持续校准、产品定义、系统架构、上游架构、深度思考、创新、验收证据、交付、Token 经济、项目组合与可持续性；精确统计、用户自报、阶段估算、行为证据评分和不可核验项保持明确区分。
- 项目达成继续拆分定义、实现、自动验证、构建/封装、人工验收、发布/在线回读六道门；Chat 没有统一精确 Token 导出时，不把可见字符伪装成 Token，也不与 Codex 本地统计直接相加。

### 再次核验、不可变履历与双重报告

- 每次再次核验都会依据当前证据重评完整网络；历史分数不是锚点、下限、能力上限或固定分母。量表变化时先做维度映射，只有可比维度显示数值变化，不可比项明确标注“量表变化，不直接比较”。
- 本地履历采用 append-only 记录、前序节点与 SHA-256 哈希链；旧记录和旧报告不会被覆盖。哈希不符、前序缺失或出现未索引节点时停止连续性结论，不会悄悄从零开始。
- 默认同时提供原版高密度七章能力驾驶舱和一份可复制、可保存的完整文字评估表单；核心、能力簇和全部维度均为整块可点击、可键盘聚焦的原生按钮。权威保存由确定性脚本完成，浏览器下载只作为便携副本。
- Host Front Door、Codex/Claude 清单、DSH Full 候选、README 和安装核验同步为 20 Skills；“照镜子”仍是 TavernWeave 本体模块，不拆成独立软件或单独发布单元。

## 1.2.0 - 2026-08-17

### 脑暴模式 · 许愿工坊

- 新增第 19 个 Skill `orchestrate-project-blueprint`，把一句模糊愿望收束为项目类型、承载面、四态决策、Core Spine、First Playable/Usable、Growth Tracks、Parking Lot、总设计案、分级蓝图与 `NEXT.md`；适用于角色卡和普通 Vibe Coding。
- 脑暴按方向分配动态轮数：外围 1、常规 2、核心 3、基础 4，硬上限 5；每轮共享 2–4 个真正决策，达到上限后只能冻结、停车、换方向或由驾驶员明确追加一轮，防止沿一个方向无限发散。
- 蓝图按体量分为单蓝图、最多 5 个领域蓝图的蓝图集、以及最多 3 层/9 个直属蓝图的巨型项目集。子蓝图渐进提取，不预建空壳；执行期 `runtimePersistentBlueprintBudget = 0`，适用于任意活动步骤。可观察错误、失败证据、未满足退出条件或实际阻塞允许开启一层非持久问题支线，关闭后必须回到父步骤。
- 新增总设计案、蓝图索引、领域蓝图、阶段合同和 `NEXT.md` 模板，以及拒绝覆盖的初始化器和项目权威验证器；自动化不能授予驾驶员验收。

### Soul 三席联席与前端适配门

- Soul 增加 `soul-ensemble-portable`：`脑暴模式，Soul 联席`、`三人一起脑暴` 或 `Soul 三席就位` 让阿瞳、MTTT.sir、强尼·银手以同一 Agent 的三个标记镜头参与脑暴，并由 `[本轮收束]` 维护共享决策账本；不伪装三个独立模型、记忆或权限。
- 阿瞳负责项目类型、用户价值和创作核心；MTTT.sir 负责技术、功能、状态与交互逻辑门；强尼负责视觉层级、动效目的和前端形态。三席可以具体夸奖，也可对方案尖锐吐槽，但仍保留安全词、证据门与人格边界。
- 新增前端承载面结论：`recommended / fit / reason / fallback / reopenWhen / driverOverride`。同层或独立前端不适合时必须明确劝退；驾驶员坚持也不能改写“不推荐”，并强制保留原型与真实宿主验收。
- 老作品复用必须先检查真实稳定产物，再标记为复用、改造、仅参考或拒绝；“旧”“喜欢”“曾发布”都不自动等于可移植。

### 前门、路由与 DSH 离线候选

- Host Front Door 升至 `1.2.0`，加入脑暴、三席联席、首版开跑、前端劝退和反递归命令；若第 19 个 Skill 缺失，必须明确报告扫描位置，不能模拟成功。
- Library 路由加入总设计案、蓝图、首版和 Vibe Code 意图；安装清单升至 19 Skill，核验回执改为 `19/19`。
- DSH TW Lite Full 离线候选暴露 19 个 Skill；Entry 改为 Soul、Library、Project Blueprint、Builder 四入口。仍未完成真实 DSH、模型智力 A/B、跨平台和真实酒馆验收，不宣传正式兼容。
- replay 扩展为 39 个正向与 45 个对抗案例，覆盖三席联席、巨型蓝图集、前端劝退、方向预算、任意步骤递归膨胀、真实问题临时细分与强制回归、首版口令越权和假多 Agent 声明。

## 1.1.1 - 2026-08-17

### 奶人教程导航热修

- 将 `05.1` 至 `05.4` 正文移回第五章之后，使目录顺序、正文 DOM 顺序与视觉阅读顺序一致；不再发生正文位于 `00` 时被后置的 `05.4` 覆盖高亮。
- 目录点击改为显式目标定位，移动端先关闭目录并恢复页面位置，再滚到目标；目录激活算法改为按真实正文顺序计算，并用动画帧节流滚动与缩放更新。当前项会自动滚入目录可视区，顶部计数改为按实际目录条目动态生成。
- 新增独立的 `03.3 Codex / Claude Code 雷达` 入口，标明 Codex Radar 当前可用、Claude Code Radar 暂时关闭，并提供 Electricity Bench 作为跨 Agent 补充观察站；状态日期固定为 `2026-08-17`，避免把第三方站点写成永久承诺。
- 新增教程目录结构、锚点顺序、雷达入口和动态导航的回归测试；整仓验证通过 `18 Skills / 280 个文本文件`。1440px 与 390px 真页面验收覆盖目录点击、直接锚点、上下滚动跟随、抽屉关闭/回显、横向溢出与控制台，均通过。

## 1.1.0 - 2026-08-17

### Host Front Door 与 A0 loop

- 新增 Codex `AGENTS.md` 与 Claude Code `CLAUDE.md` 的可选全局 Host Front Door。安装/更新会明文推荐全局入口，并支持状态检查、diff 预览、安装、升级和移除；只维护带版本的受控区块，保留原文、UTF-8 BOM 与换行风格，已有文件先备份。
- 安装器新增 `-AgentHost` 与 `-HostFrontDoorAction`，默认只明文推荐，不静默改全局规则；规则文件缺失、区块缺失、过期、同版本漂移、标记损坏、宿主文件名错误和链接路径均有确定回执或拒绝结果。
- 全局前门固化直接 Soul 口令、Skill 缺失失败回执与 A0 的“目标/红线/验收 → 写入授权 → 自动证据 → 人工验收”基础 loop，同时继续把 Skill 文件、宿主重发现、真实 ST、人工验收、Git 与 Release 分开。

### Soul v2 · 灵魂杀手

- `activate-tavernweave-soul` 扩展为阿瞳、MTTT.sir、灵魂杀手三模式状态机。`灵魂杀手！`、强尼/Relic 别名与 `/soul on soul-killer` 进入 `soul-killer-portable`；直接安全词优先退出，引用、代码和测试夹具不会误触发。
- 灵魂杀手以非官方强尼·银手同人彩蛋人格审查前端：允许尖锐吐槽可观察的页面与设计取舍，但每条判词必须绑定证据、影响、修复和复验；禁止攻击用户身份/价值/脆弱经历、阻止退出、冒充官方或现实演员，以及复制游戏台词或资产。
- 新增前端审美 rubric，覆盖视觉论点、层级、节奏、中文排版、色彩 token、组件状态、动效目的、390px/ST iframe、可访问性和 AI 模板味；截图、浏览器、真实 ST 与驾驶员审美验收仍为独立证据。

### DSH TW Lite Preview

- 基于官方 `deepseek-ai/deepseek-harness` `master` 根版本 `0.1.0-rc.5` 重新建立离线兼容合同。明确官方 `minimal` 不挂 Skill filesystem/loader，`standard` 与 `code` 才具备对应能力。
- 新增 `TW Lite Full` 与 `TW Lite Entry` 自定义预设候选：保留跨平台 shell、文件系统、Skill 与用户询问，默认移除 Web、子 Agent、工作流、Ralph、todo、goal、jobs 与 Code presentation；Entry 只用于三入口目录的 A/B，二级 Skill 路由明确降级。
- 当前只通过 JSON、预设组成和负向声明静态测试；尚未安装 DSH、配置 API、产生模型/额度调用，亦未完成 Windows/Linux/WSL、真实 SillyTavern 或智力 A/B。该版本转正前必须补真实运行证据。

### 版本与验证

- Codex、Claude 与安装 manifest 升至 `1.1.0`；安装 manifest schema 升至 2，并单独登记 Host Front Door 与 DSH Preview 制品。
- replay 扩展至 35 个正向和 40 个对抗案例，新增灵魂杀手前端审查、官方身份/版权越界与退出阻挠负向门；专项自动验证、教程桌面/窄屏浏览器检查与驾驶员体验验收均已通过。

## 1.0.1 - 2026-08-16

### 安装完整性门

- 新增机器可读的 `tavernweave-install-manifest.json`，把 V1 的 18 个正式 Skill、Soul、Library 与离线挑选页固定为同一安装合同，阻止模型把“本机旧目录数量”误当成仓库完整清单。
- 新增 `scripts/install-tavernweave.ps1`。便携目录安装会从源码完整同步 18 个官方 Skill、创建新增目录、保留无关个人 Skill，并在失败时回滚；目标末级必须名为 `skills`，盘符根、用户根、源码仓库内部目标和目录链接会被拒绝。
- 新增 `scripts/verify-install.ps1`。核验实际插件根或 Skill 根的目录、逐文件指纹、版本、Library、picker 与 Soul，只有 `18/18` 完整匹配才返回通过；默认拒绝用源码仓库冒充安装目标，新建任务后的宿主发现继续保留为独立门。
- 新增安装回归：旧 16 Skill 缺口必须先失败，完整升级和干净安装必须通过，内容漂移或 picker 丢失必须失败，无关用户 Skill 必须保留，链接目标拒绝后必须恢复已替换的旧目录。
- 安装/更新口令、奶人教程和发布校验同步要求“完整目录差异 + 实际安装回执”，不再接受“只覆盖已有 Skill 后声称更新成功”。

### 发布边界

- Codex、Claude 与安装 manifest 版本升至 `1.0.1`。安装完整性实现、自动验证、教程桌面/窄屏检查与驾驶员验收已经通过；源码、制品、远端与 Release 继续分别留证。

## 1.0.0 - 2026-08-16

### 创作权威与续接

- 为长项目加入 Markdown + YAML front matter + 受限 JSON 结构块的创作权威合同、最小模板与校验器；确认、候选、待决、否决和证据状态不能重复占位，自动化不能写入驾驶员验收。
- 把长材料来源链、材料片段 → 设定声明 → 目标条目 → 复核证据并入 `tavern-card-builder`，并明确固定知识、MVU 状态、叙事检索与私有创作者画像的四层记忆边界。
- 新增能力相关的验收账本和 Finish Mode，继续分离源码、自动测试、离线制品、浏览器、真实酒馆、人工验收与发布授权。

### TavernWeave Library

- 新增 `consult-tavernweave-library`。一次安装携带 A0、31 册正式 ST 指南、C8 实验指南、82 个设计条目、38 个动效条目、18 份直接关联 Wiki 与 23 个自有本地沙盘，但按任务渐进读取。
- 新增显式发布白名单、来源/许可/脱敏/哈希清单、确定性路由器、快照生成器和完整性校验器。A1 驾驶员母板、命令式旧 B1、过程档案、本地证据、私有 RAG 与无关 AFV 域均设负向发布门。
- 新增离线挑选页，支持 ST 指南、设计、动效、Wiki、来源站、搜索、筛选、本地沙盘、键盘、窄屏、减动和 `.tw-library-selection.json`；选择状态固定为 `proposed`。
- 16 个既有工程 Skill 全部接入 Library 路由，写入型任务先读取或确认 A0，实验路线和真实宿主事实继续保留独立门。

### TavernWeave Soul

- 新增 `activate-tavernweave-soul`：`阿瞳助我！` 开启温柔指导版 MTTT，`MTTT.sir，拷打我！` 开启严格但尊重的学习检验版，支持互切和 `Soul 归位` 安全退出。
- v1 只承诺当前任务级 Portable 模式，不伪装跨任务持久化；公开包只包含脱敏人格壳、共用方法论、画像 schema 和路由合同，不包含个人 RAG 原文或云端写回。
- 两种人格共享工程事实、权限、Skill 路由和验收结果；加入直接命令解析、引用不误触发、退出优先、严格不羞辱、抗提示注入和私密画像负向测试。

### 验收与发布边界

- Codex 与 Claude manifest 升至 `1.0.0`。专项自动验证、挑选页桌面/窄屏浏览器检查与驾驶员人格体验验收已经通过；本地提交已单独授权，打包、推送与 Release 仍保留独立执行门。

## 0.5.0 - 2026-08-08

### 组件级更新交付

- 新增 `sillytavern-component-update`。用户可明确选择只生成可导入测试的正则/酒馆助手脚本组件，或生成整卡 pipeline handoff；组件模式不会产出角色卡 JSON/PNG。
- 新增 dry-run 计划、稳定 ID、输出路径、SHA-256、助手脚本按钮/数据与未知字段保留检查，避免为了修改一个组件而静默重封整卡。

### 正则、安全与数据库卡验证

- 新增 `sillytavern-render-regex-pipeline`，用 fixture 检查正则方言、placement/source、display/prompt、深度和替换结果，并明确列出离线工具无法替代的真实酒馆阶段。
- 新增 `sillytavern-rolecard-security`，只读扫描 HTML sink、动态执行、远程 JavaScript、跨帧通信、凭据形状、iframe 权限和可疑正则；报告不包含凭据值或代码长摘录。
- 新增 `sillytavern-database-rolecards`，校验卡内表结构、主键、类型、默认值、字段绑定及幂等迁移；同层兼容路线继续以 `DBR-C8-UNVERIFIED` 阻止，直到真实 SillyTavern 验收转正。

### 扩展、性能与媒体运行时

- 新增 `sillytavern-extension-dev`，提供 dry-run UI 扩展脚手架、manifest/入口/hook 校验和惰性能力快照门；默认不安装、不更新、不刷新真实酒馆。
- 新增 `sillytavern-rolecard-performance`，脱敏统计整卡、提示词、世界书、正则、助手脚本、远程引用与内嵌数据预算，并独立校验具名真实环境采集的 p50/p95 样本。
- 新增 `sillytavern-media-live2d-runtime`，校验本地媒体哈希、远程依赖、预加载预算、Tavern Helper 音频通道与 Live2D provider/fallback/销毁绑定；离线阶段不下载或执行远程资产。

### 发布门

- 七个新 Skill 均附 Node 脚本和可复跑 fixture；正式校验新增 JavaScript 语法检查与逐文件 Node 测试。
- replay 路由扩展到组件更新、正则阶段、安全审计、数据库卡迁移、扩展工程、大卡性能和媒体生命周期，并继续区分静态证据与真实运行时验收。

## 0.4.0 - 2026-07-26

### 新增角色卡类型识别

- TW 阵列现在会根据角色卡源码、卡内脚本和打包结果识别纯文字卡、MVU 卡、MVU Zod 卡和混合型角色卡，再执行对应检查。
- 纯文字卡不会再收到无关的 MVU、Zod、正则或脚本安装提醒。

### 新增配套资源提醒

- MVU Zod 卡会分别核对卡内变量结构脚本、国内/国外 MVU Zod 脚本、必需正则及其他助手脚本，发现缺失或启用状态错误时会明确列出，不再静默跳过。
- 依赖说明会区分已经随卡封装的内容、需要启用的酒馆扩展、运行时联网加载的内容以及仅供开发使用的工具，避免把所有依赖都写成用户安装项。
- 卡内 MVU Zod 脚本会继续按照角色卡既有的 Git/CDN 地址加载运行包；配套脚本已经随卡提供时，不要求用户另外安装 Zod。
- 国内版与国外版脚本会按照角色卡原有策略检查是否齐全以及哪一份应当启用，避免漏装、错选或同时启用。

### 组装与发布检查

- 缺少角色卡运行所必需的变量结构脚本、MVU Zod 国内/国外脚本、正则或其他助手脚本时，TW 会阻止组装或发布，直到缺失项得到处理。
- 远程加载内容不能只以“链接可以打开”作为完成依据；最终验收仍需在真实 SillyTavern 环境中确认脚本已经执行、相关功能可以正常使用。
- 升级 TW 不会自动改写已有角色卡；上述识别和提醒会在后续组装、补全或发布任务中生效。

## 0.3.0 - 2026-07-25

- Add independent custom CoT design and authoring for text cards, MVU cards, hybrid cards, plot direction, character behavior, NPC scheduling, system judgment, and output validation.
- Define the default `preset main CoT + card-specific increments + conditional modules` architecture, including stable phases, rule IDs, insertion order, semantic deduplication, prompt budgets, and generated full fallbacks.
- Separate author-written CoT prompts from hidden model reasoning, visible character thoughts, MVU `<analysis>`, update-model analysis, Zod schemas, and deterministic script calculation.
- Add ready-to-use lightweight, character/plot, and ensemble/system CoT templates plus explicit plot/update model routing and LLM/script ownership guidance.
- Define MVU zod same-generation and extra update-model routing, including marker matching, activation independence, shared-context budgeting, and a dual-mode acceptance matrix.
- Require card-bound and co-delivered worldbooks to resolve from the active manifest by stable ID and remain version- and content-aligned with maintained source.
- Extend manual replay coverage to 14 forward and 12 adversarial cases for custom CoT, dual-model prompt routing, script ownership, and stale worldbook packaging.

## 0.2.0 - 2026-07-22

- Add project-provided watch builds to the card-pipeline adapter contract.
- Connect source rebuilds, Tavern Helper real-time listener reloads, and real-SillyTavern execution evidence across the pipeline, embedded UI, and runtime-debug skills.
- Keep watch output as a development candidate and require a production build for final acceptance and release.

## 0.1.0 - 2026-07-22

- Establish the TavernWeave plugin and personal marketplace entry.
- Consolidate the four-part code cleanup workflow.
- Split rolecard authoring, components, pipeline, API, runtime, and embedded UI responsibilities.
- Add publishable derivatives for shadcn/Tailwind UI work and rolecard workshop operations.
- Pin API navigation to reproducible public upstream revisions without vendoring declarations.
- Gate releases on Python tests plus fingerprinted manual forward/adversarial replay evidence.
- Add a guarded personal-marketplace registration command and ESM-aware Tailwind config output.
- Add Claude Code plugin and marketplace manifests without duplicating the Skill array.
- License TavernWeave-authored material under PolyForm Noncommercial 1.0.0.
