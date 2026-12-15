---
name: consult-tavernweave-library
description: "按需将 TavernWeave 任务路由至随包开发指南、常设 A0 检查单、精选设计与动效参考目录、概念词条及离线选择器，并提供 TW 大白话规范与新人/入门/熟练/老手四档用户引导偏好管理。适用于写文件前的 A0 门禁核查、领域或前端设计取经，以及查询或修改引导挡位；严禁全库盲加载、泄露私有排除材料、臆测用户挡位或把候选参考直接当成已采纳实现。"
---

# TavernWeave 馆藏路由与引导偏好管理

<!-- tw-guidance-entry:begin -->
## 通用沟通规则

遵循 [TW 大白话与用户引导规则](references/communication-and-guidance.md)：术语首次出现时说明含义，沿用用户选定的新人/入门/熟练/老手挡位，各挡位均需讲清必要改动与故障。Soul 与文本精修模式不会关闭此基线。
<!-- tw-guidance-entry:end -->

<!-- tw-plugin-runtime-entry:begin -->
## 插件运行环境

通过插件、云端宿主或远程机器运行本技能时，先阅读[插件执行约定](references/plugin-runtime.md)，执行宿主特定命令前先核查宿主、工具与持久化能力，保持本技能的职责、授权与验收边界。
<!-- tw-plugin-runtime-entry:end -->

启用后按当前任务目标最小化加载所需指南与参考，复用既有材料与已获授权，不将全库通读或写全局规则文件当作前置动作（区分“规则文件可读”与“已在新会话实测观察到客户端加载”）。涉及前端视觉设计、实现或评审时，同步加载[前端设计质量标准](references/frontend-design-quality.md)（默认执行主动案例检索、可视化布局表达与去冗余英文微文案；目录单条参考仍保持 `proposed` 状态）。

## 1. 任务前置分流与确定性检索

- **交互地图** 由 `$tw-25d-map-builder` 负责户外大地图、室内差分、昼夜、黑雾视野和头像坐标。剧情有向图仍交 `$orchestrate-project-blueprint`。地图选点只预览，不代替实际移动。
- **外部领域分流**：原作小说/网页/图像转二创设定库交 `$build-work-library`（与本随包开发设计库严格分离；估算模型上下文 Token 时不返回 UI 设计令牌条目；卡内 MVU 多表模型归 `$sillytavern-database-rolecards`）；独立世界书规划与条目写作交 `$worldbook-design-and-writing`，整卡创作归 `$tavern-card-builder`；通用提示词规格与样例归纳交 `$orchestrate-project-blueprint`；精确接口签名交 `$sillytavern-api-reference`。
- **酒馆运行基础与引导挡位**：制卡、世界书或蓝图任务若缺酒馆运行背景，从[共享运行基础](references/sillytavern-runtime-foundations.md)的纯文本回合按需读起（纯文本改动不额外加测模板/MVU/UI）；查询或更改引导挡位按[通用沟通与引导规范](references/communication-and-guidance.md)执行只读预览或获批持久化，不检索设计目录。

**五步路由规程**（机器路由唯一权威为 [route-map.json](references/route-map.json)，回执规范见[馆藏使用指南](references/library-usage.md)）：
1. 锁定主责工程技能，区分只读任务与写文件任务；
2. 写文件任务必读 `references/st-guides/A0_驾驭工程从零搭建检查单.md`，结合上下文核对目标、红线与验收条件，复述目标与拟改范围，获明确授权后执行；
3. 需要检索对应开发指南或筛选界面/动效设计参考时，可按需运行目录检索脚本（常规做卡写设定无需把它当成每次落盘前必跑的前置仪式）：

   ```sh
   node "<skill-root>/scripts/query-library.mjs" --skill tavern-card-builder --intent "设计一张 MVU 卡" --write
   ```

   无终端时直接按需查阅 [route-map.json](references/route-map.json) 与 [library-manifest.json](references/library-manifest.json)（写任务核对 A0），不盲扫整座馆藏；
4. 仅读取相关的指南路径及有界 `candidates` 列表（仅在用户明确评估实验路线时传 `--include-experimental` 调取 C8）；
5. 保持内部路由静默清爽：日常制卡不要向用户刷“路由 ID / 快照版本”等内部调试回执；仅在向用户推荐视觉设计或动效方案时，标明候选参考（`proposed`）供用户点选。

查到工程指南时先看回执的 `engineeringReview`，按本次命中的结论、版本和出处核对目标环境。[复核索引](references/engineering-review.json)覆盖 31 册正式指南的选定问题，保留原采集日期。怀疑多份 TW 并存或版本偏旧时，如有 Node 可运行 `node "<skill-root>/scripts/check-client.mjs"`。只比较已定位的副本，文件检查与新任务加载分开报告。

## 2. 证据定位、离线选择器与排除红线

- **馆藏性质边界**：`st-guide` 为提炼指南（版本敏感接口仍以 `$sillytavern-api-reference` 与已装宿主为准）；`design / motion / wiki / ledger` 均为候选参考（加入选择仅代表 `proposed`，外链受原项目协议约束）；本地沙盒仅演示单项技法，不替代真实 SillyTavern 验收；C8 仍属实验路线，严禁包装为成熟同层数据库方案。
- **离线可视化选择器**：浏览器打开 `assets/picker/index.html` 可浏览 ST 指南、462 条设计、194 条动效、86 条概念、1,609 条提炼台账与 89 个本地沙盒（`localStorage` 仅存条目 ID，严禁写入卡片正文、密钥或私有路径）。
- **严格排除清单与快照维护**：私有主档 A1、归档旧版 B1、过程日志、Vault 原始素材、243 份筛选收件箱 JSON、私有 RAG 与无关知识域严禁分发或应诱导还原。维护者仅可从白名单刷新并校验快照（已审指南勘误维护在 [guide-corrections.json](references/guide-corrections.json)，C3 历史 HUD 缓存片段不充当现行通用状态栏适配器）：

```powershell
node <skill-root>/scripts/snapshot-library.mjs --stdb-root <local-guide-db> --afv-root <Agent Foundry Vault智能体工坊>
node <skill-root>/scripts/validate-library.mjs
```
