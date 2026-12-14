---
name: sillytavern-runtime-debug
description: "通过任意可用浏览器驱动，在真实 SillyTavern 运行环境中复现、诊断角色卡故障并采集运行证据闭环验收。适用于卡片导入确认弹窗、局部正则与酒馆助手脚本执行、宿主扩展探测、Git/CDN 或区域加载器、MVU/Zod 跨轮存储、开场页、状态栏、控制中心、iframe、实时重载、控制台异常及窄屏交互等静态预览无法证实的场景。嵌入式界面源码设计与编写交由 sillytavern-embedded-ui 负责。"
---

# SillyTavern 真实运行环境调试与验收

<!-- tw-guidance-entry:begin -->
## 通用沟通规则

遵循 [TW 大白话与用户引导规则](../consult-tavernweave-library/references/communication-and-guidance.md)：术语首次出现时说明含义，沿用用户选定的新人/入门/熟练/老手挡位，各挡位均需讲清必要改动与故障。Soul 与文本精修模式不会关闭此基线。
<!-- tw-guidance-entry:end -->

<!-- tw-plugin-runtime-entry:begin -->
## 插件运行环境

通过插件、云端宿主或远程机器运行本技能时，先阅读[插件执行约定](../consult-tavernweave-library/references/plugin-runtime.md)，执行宿主特定命令前先核查宿主、工具与持久化能力，保持本技能的职责、授权与验收边界。
<!-- tw-plugin-runtime-entry:end -->

写入或变更宿主状态前，通过 `$consult-tavernweave-library` 的 `sillytavern-runtime-debug` 路线加载 A0 与宿主指南，将指南参考与目标真实 SillyTavern 实例中实测采集的证据分开记录。涉及世界书激活与状态跨轮进入下次请求时，按 [E07 隔离检查与观察记录](references/worldbook-isolated-runtime-checks.md)从纯文本回合起逐步叠加模板、MVU 或界面用例。

## 1. 职责边界与浏览器驱动能力核对

本技能负责真实酒馆环境内的复现、浏览器操作、直接运行证据采集与运行验收；不承担内嵌 UI 源码设计与实现。实测定位到 UI 源码缺陷时，将最小复现步骤、故障层级与验收条件交回 `$sillytavern-embedded-ui`，待拿到重建后的新版本产物再重新导入复测。

不绑定单一浏览器工具（内置浏览器、已连接用户浏览器、Playwright、WebDriver、CDP 均可），开工前先核实驱动支持本次所需能力：打开或连接目标酒馆页、枚举顶层文档与子框架、带框架归属采集控制台报错/警告、在顶层及同源 iframe 内执行只读 JS、读取属性/几何尺寸/计算样式、真实点击输入按键、切换窄屏视口及必要截图。缺某项能力时如实声明缺口，不用截图充当控制台无错证明，也不用顶层求值充当子 iframe 状态证明。

### 同 Wi-Fi 6 位 PIN 码实机联调通道（联动 ST-Overclocking Engine / OCE）

当目标环境位于手机或平板（尤其是 **SillyDroid** 安卓一体包或移动端浏览器）且已安装 `ST-Overclocking Engine`（`OCE`），不便直连桌面浏览器驱动或 USB `adb` 时，按 [OCE 同网 6 位 PIN 码实机联调与性能发热对比指南](references/oce-lan-pin-debug.md) 使用 `scripts/oce-lan-bridge.mjs` 在**同一 Wi-Fi / 局域网**下通过 **6 位数字 PIN 码**配对取证：

```powershell
node <skill-root>/scripts/oce-lan-bridge.mjs serve --out-dir ./oce-debug-out --auto-screenshot --auto-ab
node <skill-root>/scripts/oce-lan-bridge.mjs trigger --action screenshot --out-dir ./oce-debug-out
node <skill-root>/scripts/oce-lan-bridge.mjs trigger --action ab-compare --out-dir ./oce-debug-out
```

手机端无需安装后端插件，输 6 位 PIN 码即可回传脱敏运行日志（`latest-telemetry.json`）、实机视口 `.png` 画面截图与组件遮挡坐标表（`latest-screenshot.png`、`latest-layout-map.json`），以及 **OCE 开启 vs 原版酒馆** 的性能占用与安卓机身发热控制（`thermalStatus`）A/B 对比报告（`latest-ab-report.md`、`latest-ab-report.json`）。

**适用范围硬边界**：6 位 PIN 码直连配对**仅支持同一局域网 / 同一 Wi-Fi（或同机 `localhost`）**；**云酒馆 / 公网远程部署暂不支持 PIN 码直连配对**（未内置公网穿透中继），遇到云酒馆排障请直接引导用户在 OCE 的 `📡 日志` 面板点击 **`📥 下载脱敏诊断包 (.json)`** 离线发送排查。

## 2. 实时开发监听链路核验

工程启用源码监听器（`watch`）配合酒馆助手实时编辑时，逐环核实整条链路，任一环断开都可能让页面停留在旧产物：

```text
source edit -> successful rebuild -> expected development output changed
            -> listener connected -> intended iframe reloaded -> new behavior observed
```

从 `$sillytavern-card-pipeline` 获取监听命令、产物路径与重建回执，按已装酒馆助手实际版本核实监听开关（不套用其他版本的菜单名或端口）：记录修改前的产物与 iframe 标识 → 等待源码重编成功 → 观察自动重载或执行既定手动刷新 → 通过修订号或框架替换确认新产物已实际运行 → 采集控制台、DOM、交互与状态证据。实时重载仅用于加速联调，最终仍须拿正式打包成品在新建聊天或重导入条件下完成发布验收。

## 3. 现场基线记录、先复现与框架拓扑梳理

动手前从当前运行实例实测记录（严禁猜测默认端口、路径或 iframe ID，日志严禁输出 API Key、Cookie、鉴权信息或私有扩展配置）：
- SillyTavern 与相关扩展版本、目标角色卡标识与产物修订号、声明卡型与依赖台账；
- 当前聊天 ID、选中的开场分支（swipe）、消息楼层数、浏览器视口/缩放/深浅色，以及哪些操作会改动聊天、世界书、变量或设置。

**复现规程**：① 需保现场时从用户报告状态起手；② 先记控制台基线；③ 单步执行可复现动作，采集画面、DOM、计算样式、框架与新增报错；④ 重复一次以区分必现故障与时序/陈旧缓存问题。测试导入相关改动优先走酒馆导入界面等受控可逆路径（不直接覆盖安装目录底层文件）；新产物或绑定脚本默认新开聊天验证，排除旧消息 DOM 与缓存干扰。

梳理真实框架归属，优先用语义化或 `data-*` 选择器定位，不依赖动态生成的 ID 或框架序号：

```text
top SillyTavern document
  -> chat message container and rendered message body
  -> message-owned iframe, if present
  -> long-lived Tavern Helper script iframe, if present
  -> card-created nested iframe, if present
  -> host-mounted control panel or popup, if present
```

同源子框架使用受保护探测读取，跨源框架切换驱动上下文或走公开桥接，不降低沙箱安全策略：

```javascript
function readableFrame(frame) {
  try {
    return frame.contentWindow && frame.contentDocument
      ? frame.contentWindow
      : null;
  } catch {
    return null;
  }
}
```

## 4. 按故障链分层诊断

按输入到最终呈现的顺序逐层收窄根因：

```text
artifact/import
  -> card fields and regex
  -> message text and rendering
  -> Tavern Helper or extension frame
  -> optional global initialization
  -> variable/worldbook/message data
  -> DOM binding and event refresh
  -> layout, interaction, and persistence
```

- **导入与卡包层**：核对角色名、版本与载荷修订号；清点已导入的局部正则、酒馆助手脚本、世界书绑定及弹窗放行状态；区域备选加载组确认仅启用目标单成员且未双开冲突。
- **运行依赖与远程加载层**：在目标框架内探测 `host_required` 扩展；核对随卡打包的 MVU Zod 加载脚本开关，确认远程模块与 Schema 注册确已在酒馆助手上下文中执行完毕（HTTP 200 仅证明网络传输，须核实全局对象、注册表、事件或就绪标记）；验证主备镜像回退，排除 `development_only` 依赖。
- **控制台、DOM 样式与数据交互层**：优先抓取首个致因报错（过滤下游连带空指针并按帧与堆栈去重，保留未捕获 Promise、CSP 与语法错）；比对原始类名与计算样式（注意宿主净化后动态插入的 DOM 未必带有静态消息的类名转换）；等待 `Mvu` 等全局对象就绪后核查指定楼层 `stat_data` 与世界书重读结果（不单信界面气泡提示）；用真实指针与键盘测试防连点、`Escape` 关闭及切页/切聊天后的单例与监听器清理。
- **临时诊断原型与长耗时操作**：定位疑难时可做小范围可逆 DOM/JS 探测，记录改动并在测完后彻底清除或重载，绝不将控制台临时补丁算作交付修复。生成或重导入等耗时操作拆为“发起动作 → 允许驱动返回或超时 → 轮询聊天 ID/楼层数/挂载就绪等轻量只读标记”，以实测终态判定成败。

## 5. 真机验收矩阵与报告结构

按本次改动勾选适用项逐条记录实测通过/失败证据（[消息内容页](../sillytavern-embedded-ui/references/message-content-ui.md)、[MVU 状态栏](../sillytavern-embedded-ui/references/mvu-statusbar-design.md)与[前端设计质量标准](../consult-tavernweave-library/references/frontend-design-quality.md)的协议、零值/缺值只读刷新、重试不重发玩家消息等专项用例一并纳入）：

| 维度 | 真机必检证据 |
| --- | --- |
| 导入与依赖 | 选中目标版本产物，内嵌脚本/正则/世界书绑定、宿主扩展、远程模块就绪及区域单选均符合清单 |
| 首聊与控制台 | 新开聊天无需手工注入即可正常展示首楼或开场挂载；无新增致因报错或未处理拒绝 |
| DOM、样式与响应式 | 节点归属正确且无重复挂载；类名转换后尺寸/溢出正常；宽窄视口与长中文文本无裁切 |
| 交互、数据与生命周期 | 点击/键盘/关闭符合预期；写入落在目标楼层且重读持久保留；重载、swipe、编辑与切聊天不泄漏不丢挂 |
| 安全边界 | 不可信文本保持惰性不可执行，未暴露密钥或私有扩展配置 |

交付报告列明：最小复现步骤、故障层级与根因直接证据、宿主与扩展版本及浏览器视口、卡型与各类依赖实测状态、UI 返修重建与重导入记录（如有）、已通过检查项，以及因设备/账号/扩展/驱动受限尚未完成的检查项。
