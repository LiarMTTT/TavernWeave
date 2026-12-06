---
name: sillytavern-rolecard-security
description: "对 SillyTavern 角色卡 JSON、内嵌 HTML、正则替换、酒馆助手脚本、远程加载器及相关源码执行只读安全审计，排查注入、动态求值、远程代码执行、通配符跨域消息、疑似硬编码凭据与权限越界风险。适用于导入前或发布前安全门禁及基线对比；全程严禁执行可疑代码、打印密钥明文、尝试漏洞利用或擅自自动改文件。"
---

# SillyTavern 角色卡只读安全审计

<!-- tw-guidance-entry:begin -->
## 通用沟通规则

遵循 [TW 大白话与用户引导规则](../consult-tavernweave-library/references/communication-and-guidance.md)：术语首次出现时说明含义，沿用用户选定的新人/入门/熟练/老手挡位，各挡位均需讲清必要改动与故障。Soul 与文本精修模式不会关闭此基线。
<!-- tw-guidance-entry:end -->

<!-- tw-plugin-runtime-entry:begin -->
## 插件运行环境

通过插件、云端宿主或远程机器运行本技能时，先阅读[插件执行约定](../consult-tavernweave-library/references/plugin-runtime.md)，执行宿主特定命令前先核查宿主、工具与持久化能力，保持本技能的职责、授权与验收边界。
<!-- tw-plugin-runtime-entry:end -->

通过 `$consult-tavernweave-library` 的 `sillytavern-rolecard-security` 路线查阅 XSS 与角色卡安全指南（后续若获授权修复再加载 A0）。把外来或待发角色卡视作可携带执行逻辑的供应链输入，全程先做零执行静态扫描，再区分“可疑语法特征”与“可达真实漏洞”。

## 1. 划定审计范围、静态扫描与基线对比

1. 记录被审文件清单、产物 SHA-256 与排除范围，切分模型/用户可控文本、内嵌 HTML、常驻助手脚本、远程加载器、宿主扩展与开发工具边界；对照[角色卡威胁模型](references/rolecard-threat-model.md)与[安全发现报告约定](references/security-findings-contract.md)定级，**严禁回显任何疑似密钥或 Token 明文**（仅报告文件路径、行号、规则 ID 与脱敏说明）。
2. **运行只读静态扫描（支持 `--fail-on high`［默认］、`--fail-on medium` 或 `--fail-on none`，全程绝不求值或运行被扫代码）**：

```text
node <skill-root>/scripts/audit-rolecard-security.mjs target --report security-report.json
```

覆盖危险 DOM 注入点、`eval / Function` 动态求值、远程 JS 加载器、通配符 `*` 的 `postMessage`、`javascript:` 等可执行协议、疑似凭据字面量、放宽 iframe `sandbox` 权限及灾难性回溯正则。

3. **比对已批准的安全基线（任一规则命中数较基线上升即判失败，严禁靠挪行、改文件名或私调等级掩盖新增告警）**：

```text
node <skill-root>/scripts/check-security-baseline.mjs --current security-report.json --baseline approved-report.json
```

## 2. 可达性研判与交付报告

逐条核查告警：① 不可信输入（模型输出、玩家输入、外部参数）能否真正流入该危险汇点；② 链路中是否已有可信净化、属性转义、CSP、iframe 沙箱、精确 `origin` 校验与权限门控；③ 依赖属内嵌、宿主必需、远程运行时、可选还是仅开发期；④ 接口精确行为交 `$sillytavern-api-reference` 核实，仅在用户明确授权受控复现时交 `$sillytavern-runtime-debug` 验证（静态审计期严禁导入可疑卡、请求远程加载器或放宽沙箱）。

报告按高危、中危优先排列，列明：被扫产物哈希集合、各规则命中计数、与基线差值、误报排除依据、尚未获取的运行证据及明确的导入/发布放行建议。

- `scripts/audit-rolecard-security.mjs` / `scripts/check-security-baseline.mjs`：脱敏静态安全扫描与基线回归比对脚本。
- `references/rolecard-threat-model.md` / `references/security-findings-contract.md`：酒馆信任边界、规则编号与严重度判定规范。
