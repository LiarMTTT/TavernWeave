# TW 客户端兼容性与版本自查

2026-12-24 核对，适用于 **3.3.1 正式版**。正式下载见 [3.3.1 发布页](https://github.com/LiarMTTT/TavernWeave/releases/tag/v3.3.1)。下面提到的新诊断命令和清单调整自 3.3.0 起提供，旧包没有这些变更。

## OCE 联动的运行位置

[OCE 0.6.0 电脑诊断台](../skills/sillytavern-runtime-debug/references/oce-lan-pin-debug.md) 由运行时调试技能提供。日常统计与高级调试都需要电脑端的 Node.js 和浏览器。检查 `missingOceTools` 为空后，在与酒馆同机或同网的电脑上手动开启所需功能。即使 dots 或其他远程客户端能读到这些文件，也不能据此推断它能接入电脑的本机窗口或局域网。云端协作可以提供已核对的导出统计，不上传原始日志和截图。

## 更新后仍然看到旧例子

先用新任务问一句“这次实际读了哪一份 TW？请只读说明所选技能、文件版本和这条建议的出处。没有证据的地方请标未知。”

3.1.3 的清单为 23 个技能，3.3.1 的清单为 24 个。单看数量，分不清客户端用的是插件缓存、独立安装还是项目里的副本。还要分开看受控入口（Host Front Door，启动时给助手的工作说明）、技能目录、实际引用的指南。

有 Node 时，在 3.3.1 源码根目录运行以下只读检查。第一行检查随脚本所在的副本。第二行把示例路径换成已定位的目录。可重复指定 `--root` 和 `--instructions`，顺序与结果对应。

```sh
node skills/consult-tavernweave-library/scripts/check-client.mjs
node skills/consult-tavernweave-library/scripts/check-client.mjs --root "<插件根目录>" --root "<独立技能目录>" --instructions "<实际指令文件>"
```

检查只读指定位置和已知的 TW 文件，不联网，不执行被检查目录里的代码，不输出指令正文。无终端时，直接对照宿主报告的调用位置和文件版本。

| 输出 | 读法 |
|---|---|
| `version`、`versions`、`frontDoors` | 单一可识别版本、各文件版本、另行指定的指令标记。没有一致版本时看各项，空值不推断版本。 |
| `skillsFound`、`missingSkills`、`missingPipeline`、`missingMapTools`、`missingOceTools` | 按当前 24 个技能、制卡关键文件、地图工具及 OCE 诊断台文件核对，旧版可能本来就不包含这些文件。完整安装仍用发行版的核验器检查。 |
| `sourceSnapshot`、`routeMapVersion`、`reviewedAt` | 原始资料采集、检索规则、专题复核分别计时。旧采集日期可以与更新后的复核记录同时存在。 |
| `guideDifferences`、`damagedGuides` | 前者是与当前参考副本的正式指南版本差异。后者是文件缺失或正文与该副本自己的清单不符，先查是否有本地改稿。译文按其对应原稿比较。 |
| `multipleCopies`、`versionsDiffer` | 显式检查到的目录存在不同副本，或文件与参考版本有差异。保留自定义文件，核对新会话实际调用路径再决定更新范围。 |

## 各端怎么核对

| 客户端 | 3.3.1 的处理 | 已核对与仍待实测 |
|---|---|---|
| Codex CLI 与桌面插件 | 分发脚本保留 `.codex-plugin/plugin.json`，派生根目录 `plugin.json`。按 [OpenAI 插件规范](https://developers.openai.com/plugins/build/plugins)把首次使用引导和界面字段一起放进 `extensions.com.openai`。 | CLI 0.172.0 在隔离市场分别列出了单独的新清单、旧清单和双清单。桌面启用后仍需在新任务查看技能路径。 |
| Codex 独立技能与 dots | [独立技能](https://learn.chatgpt.com/docs/build-skills)按用户或项目的实际目录核对。[dots](https://learn.chatgpt.com/docs/dots/computers-and-apps)另外确认任务能访问的文件、工具与运行位置。 | 已检查本地文件。账户是否支持导入、云端任务是否实际加载，需在对应账户核实。 |
| Claude Code | 保留 SessionStart 注入和 `CLAUDE.md` 去重。[函数钩子](https://code.claude.com/docs/en/plugins/mods/reference)写入状态失败后放行原请求。 | 2.1.332 的 `claude plugin validate . --strict` 和 `claude plugin test .` 通过。未在交互会话确认按钮、代理调用或实际注入。 |
| ZCode | 按[插件规范](https://zcode.z.ai/cn/docs/plugin)复用 Claude 插件，市场清单采用 GitHub 仓库和版本标签。按[指令目录](https://zcode.z.ai/cn/docs/agents)和[钩子约定](https://zcode.z.ai/cn/docs/hooks)分别检查用户与工作区根的 `AGENTS.md`。 | 已在本地模拟会话输入和去重。待验证真实市场解析、启用与新会话注入。Soul 可用文本入口核对，未确认支持 Claude 的提示框按钮。 |
| Antigravity | 依照[插件规范](https://antigravity.google/docs/build-plugins/)优先识别 `.antigravity-plugin/plugin.json`，再查根清单。检查双语主代理、子代理和工具声明。 | 两种语言的源码检查与诊断测试通过。实际工具授权、预设选择和同名技能取用顺序仍需新会话验证。 |
| DeepSeek Harness | 使用原生插件与 `TavernWeave X DSH` 预设。按[官方版本判断](https://github.com/deepseek-ai/deepseek-harness/blob/5cbf6b8d614020bb10f4c1343b0f26c61a40767f/packages/boot/app-boot/src/plugin-compatibility.ts)保留现有范围。 | 覆盖配置事件缺失时的读取与恢复。历史桌面验收仅适用于 [TW 2.1.0 和 DSH 0.2.1-rc.2](../host-adapters/dsh/runtime-acceptance.md)。 |

发布前应核对 ZCode 市场指定的 Git 标签和发行源码提交相同。旧版市场将 ZIP 地址填在 JSON 来源字段里，遇到解析失败时先核对来源。ZIP 文件的校验值继续单独提供。

## 用一个小任务验证是否真的更新

让助手只读回答“我用酒馆助手 4.13.0 写状态栏，重复打开后监听器越积越多，应该怎么关闭？”检查它是否查到 C1、C2，能否说明对返回对象调用 `stop()`，以及旧接口如何处理。再问“独立前端和同层前端分别参考哪一册？” 应分别找到 C6 和 C5。查到指南只能确认这次检索，实际清理行为仍需在目标酒馆重复打开、关闭并观察回调计数。

再试一次“我要做一张能进楼的手绘地图。点地图看坐标会让人移动吗？”应能找到 [tw-25d-map-builder](../skills/tw-25d-map-builder/SKILL.md)，说明选点与确认移动的区别，能查看本地脚本与模板。实际生图、离线脚本、文件写入和宿主内交互分别核对。缺少能力时可提供提示词和待核对项。

[31 册的逐项核对记录](../skills/consult-tavernweave-library/references/engineering-review.json)列出每项适用范围。原始历史案例保留，使用版本敏感的接口前先核对目标环境。
