# 验收证据台账

按本次改动新增或受影响的能力逐项登记验证证据。仅当测试对象、运行环境与所证结论三者同时匹配验收项时，该条记录才有效。

## 1. 记录结构

```json
{
  "id": "ACC-001",
  "capability": "Observable behavior being accepted",
  "object": "exact artifact, component, page, or card version",
  "gate": "automated",
  "environment": "named tool/runtime/device and version",
  "procedure": "repeatable steps or command",
  "expected": "observable result",
  "evidence": ["repo-relative report, screenshot label, hash, or log summary"],
  "status": "passed",
  "limitations": ["what this evidence does not prove"],
  "owner": "automation",
  "recordedAt": "YYYY-MM-DD"
}
```

- **`gate` 允许值**：`source`、`automated`、`offline-artifact`、`browser`、`real-sillytavern`、`human`、`release`。
- **`status` 允许值**：`planned`、`blocked`、`failed`、`passed`、`driver-accepted`（自动化流程严禁写入 `driver-accepted`）。

各关卡按以下顺序逐层取证，前置关卡通过不能替代后置关卡的独立证据：

```text
source checks -> deterministic tests -> artifact checks -> browser/desktop checks
              -> real SillyTavern checks -> human acceptance -> release authorization
```

## 2. 有效性判定与常见误充

一条有效证据须同时满足：① 实际触发了本次改动的目标能力；② 测的是当前版本指定产物而非同名旧包；③ 宿主相关行为已记明具体环境版本；④ 预期结果具备明确的可证伪标准；⑤ `limitations` 字段如实保留更高层级尚未验证的边界。

以下情况**不能**充当对应关卡的通过证据：
- 仅凭接口返回 HTTP 200 宣称嵌入式界面已正常渲染且可交互；
- 仅凭 Node 离线正则夹具宣称酒馆内的应用阶段、切换回复（swipe）或提示词裁剪生效；
- 测了导出的 PNG 却未核对实际加载的脚本框架名称与卡片身份；
- 仅凭桌面端截图宣称键盘导航、窄屏重排、`prefers-reduced-motion` 或无障碍达标；
- 把成品包 SHA-256 哈希当作对外发布许可。

## 3. 交接要求

每次交付统一分列“已通过 / 失败 / 受阻 / 未测试”四类清单，并写明下一道待过关卡及所需授权。
