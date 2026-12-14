# ST-Overclocking Engine (OCE) 同网 6 位 PIN 码实机联调与性能发热对比指南

> **⚠️ 适用范围硬边界（先看这条）**  
> **6 位数字 PIN 码直连配对仅支持「同一局域网 / 同一 Wi-Fi」（如手机 SillyDroid / Termux 与开发电脑连接同一路由器，或同机 `localhost` 调试）。**  
> **云酒馆 / 公网远程部署暂不支持 PIN 码直连配对**（当前未内置公网穿透中继服务器）。遇到云酒馆排障请求时，直接请用户在酒馆右上角打开 OCE 的 `📡 日志` 面板，点击右下角 **`📥 下载脱敏诊断包 (.json)`** 发送离线文件排查，无需尝试 PIN 码配对。

---

## 1. 为什么用这套通道？

在手机（尤其是 **SillyDroid** 安卓一体包或移动端浏览器）上调试角色卡前端界面、几百楼长存档卡顿与机身发烫时，传统电脑 F12 或 USB 数据线 `adb` 往往不便连接。通过 `oce-lan-bridge.mjs`：

1. **手机零后端配置**：用户在手机 SillyDroid 里只需通过 GitHub 链接安装 `ST-Overclocking-Engine` 前端扩展，无需折腾内置 Linux 目录；
2. **6 位数字 PIN 码免输 IP**：同一 Wi-Fi 下直接输入 6 位数字完成双向握手；
3. **实机视口画面截图直传 PC**：免系统录屏授权抓拍手机当前酒馆视口 `.png` 画面与元素坐标表（`latest-layout-map.json`，自动校验顶栏、满屏气泡占比、底部输入框是否遮挡、是否有未折叠的裸露 HTML 代码块）；
4. **开启前后性能与发热控制 A/B 对比**：一键在真机上自动对比 **OCE 开启 vs 临时切回原版酒馆** 的总 DOM 节点、存活 `<iframe>` 数量、滑动平均帧率、主线程长任务阻塞时长（TBT）、SillyDroid 安卓真实机身热状态（`thermalStatus`: `NONE / LIGHT / MODERATE / SEVERE`）与发热负载指数，生成 Markdown + JSON 报告与前后对比图直接落盘到电脑。

---

## 2. 标准联调流程（手机免装后端插件 · 推荐）

### 第一步：在开发电脑启动接收台
```powershell
node <skill-root>/scripts/oce-lan-bridge.mjs serve --out-dir ./oce-debug-out --auto-screenshot --auto-ab
```
终端会打印一个 **6 位数字 PIN 码**（例如 `482915`）及本机局域网监听状态。

### 第二步：在手机 SillyDroid / 酒馆输入 6 位 PIN 码
1. 点击酒馆顶栏下方的迷你胶囊 **`⚙`** 或展开 **`▸ → 📡 日志`**；
2. 在「同 Wi-Fi 6 位 PIN 码直连电脑 TavernWeave」卡片中输入电脑终端显示的 **6 位数字**，点击 **`🔗 PIN 码配对`**（若个别路由器做了跨网段隔离导致自动扫描未命中，可在旁边的可选框填一次电脑局域网 IP，后续自动记忆）。

### 第三步：在电脑随时按需抓取截图或性能发热对比
接收台保持运行时，可在另一个终端（或由 AI Agent）随时下发指令：
```powershell
# 查看当前配对设备状态、实时帧率与机身热状态
node <skill-root>/scripts/oce-lan-bridge.mjs trigger --action status --out-dir ./oce-debug-out

# 让手机 OCE 抓拍当前实机画面回传为 latest-screenshot.png
node <skill-root>/scripts/oce-lan-bridge.mjs trigger --action screenshot --out-dir ./oce-debug-out

# 让手机自动执行一次「OCE 开启 vs 原版酒馆」性能与发热 A/B 对比并回传报告
node <skill-root>/scripts/oce-lan-bridge.mjs trigger --action ab-compare --out-dir ./oce-debug-out
```

---

## 3. 反向认领流程（目标酒馆已安装 `server-plugin` 后端插件时）

若目标酒馆已执行 `install-server-plugin.mjs` 开启了 `0.0.0.0:18910` 局域网服务，面板上会直接显示酒馆侧的 **6 位数字 PIN 码**，电脑端可一条命令自动在同网段扫描认领并拉取全部证据：

```powershell
node <skill-root>/scripts/oce-lan-bridge.mjs connect --pin 123456 --screenshot --ab-compare --out-dir ./oce-debug-out
```

---

## 4. 回传到电脑的证据清单（`--out-dir`）

- `latest-telemetry.json`：默认脱敏 RP 聊天正文（仅保留标签骨架与报错堆栈、强制擦除 API Key / Cookie）的实时日志、慢正则与帧率/热状态摘要；
- `latest-screenshot.png` & `latest-layout-map.json`：实机当前屏幕渲染图与精确组件坐标体检；
- `latest-ab-report.md` & `latest-ab-report.json`（及 `oce-ab-on-*.png` / `oce-ab-off-*.png`）：OCE 开启前后的性能占用与发热控制量化对比表。
