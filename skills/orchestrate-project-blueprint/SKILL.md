---
name: orchestrate-project-blueprint
description: "Turn a vague product, character-card, frontend, or Vibe Coding wish into a bounded total design, first-playable contract, scale-appropriate blueprint, resumable NEXT handoff, and evidence-gated first implementation. Use when the user says 脑暴模式 (including 脑暴模式，Soul 联席), asks to 梳理构思/总设计案/蓝图/子蓝图/第一版, wants one-command project kickoff, wants a project progress board with evidence-based percentages and feedback, or needs to stop a long task from recursively expanding. Also use for 提示词规格/从样例归纳提示词: turn requirements or output examples into a scoped prompt contract with unseen-input checks. It may convene the TavernWeave Soul trio for labeled critique; the 联席 voice itself is loaded by `$activate-tavernweave-soul`. Do not use it to bypass repository instructions, driver approval, real-host acceptance, or a focused implementation skill."
---

# 脑暴模式 · 许愿工坊与项目蓝图编排

<!-- tw-guidance-entry:begin -->
## Shared communication

Apply [TW plain-language and guidance rules](../consult-tavernweave-library/references/communication-and-guidance.md): explain terms on first use, keep the user-selected 新人/入门/熟练/老手 level, and still explain needed changes and bugs at every level. Soul and prose modes never disable this baseline.
<!-- tw-guidance-entry:end -->

<!-- tw-plugin-runtime-entry:begin -->
## Plugin runtime

When this Skill runs through a plugin, cloud host, or remote machine, read [the plugin execution contract](../consult-tavernweave-library/references/plugin-runtime.md) at entry and apply its host, tool, and persistence checks before host-specific commands. Keep this Skill's scope, authorization, and acceptance gates.
<!-- tw-plugin-runtime-entry:end -->

把模糊构思收束为边界清晰的总设计案、首版可玩合同、匹配的蓝图与可续接的 `NEXT.md`，防止长任务边做边膨胀。用户未点名“脑暴模式 / 总设计案 / 蓝图 / 进度画板”时，普通角色卡新建、旧卡二创/续更及试玩记录调卡直接转交 `$tavern-card-builder`，无需套用软件蓝图台账；跨模块软件、前端或复合工程可从本技能定界。

写入任何文件前，先读取宿主实际生效的指令链（如 `AGENTS.override.md` / `AGENTS.md` 或等效项目规则，绝不新建更高优先级规则覆盖原项目指令），核对 `NEXT.md`、既有设计案/蓝图与 Git 状态，并通过 `$consult-tavernweave-library` 加载 A0 与所需参考资料。

## 局部提示规格与样例归纳

用户需把要求整理为提示词规格、从样例归纳规则或设计输出核验时，按 [prompt-spec-contract.md](references/prompt-spec-contract.md) 直接交付规格、提示词正文与未见输入检查（无需开启完整脑暴或新建项目蓝图；原著考据交 `$build-work-library`，文风润色交 `$rewrite-natural-prose`；有限样例仅支持归纳候选规则，不宣称还原原作者提示词或保证完全复现）。

## 1. 直接触发口令（引文与测试文本不触发）

仅将用户直接发出的口令识别为触发指令（代码、引文、夹具中的口令均按普通数据处理）：

- `脑暴模式`、`开始脑暴`：进入中性脑暴；
- `脑暴模式，Soul 联席`、`三人一起脑暴`、`Soul 三席就位`：进入三席联席（由 `$activate-tavernweave-soul` 加载联席视角）；
- `按蓝图开跑第一版`：仅在设计已由[驾驶员](../consult-tavernweave-library/references/communication-and-guidance.md#共享术语)批准且首版合同冻结后启动实施；
- `暂停脑暴`、`结束脑暴模式`：停止扩展，保留当前四态决策账本与下一关卡。

## 2. 脑暴收束五步法

1. **恢复既有权威**：区分新建、续接与旧作重制（续接沿用现有权威文件，不另立平行总设计；旧作按[旧作品复用规则](references/legacy-reuse.md)实查产物后登记 `复用 / 改造 / 仅参考 / 拒绝`）。按[主动厘清需求](../consult-tavernweave-library/references/communication-and-guidance.md#主动厘清需求)与 [brainstorm-protocol.md](references/brainstorm-protocol.md) 维护“已确认 / 提案中 / 待决定 / 已否决”四态账本；每轮聚焦单一方向、优先问 1～2 个改变产物的关键决策（三席合计上限 4 个，支持“不知道，你推荐”），达到轮次上限即冻结、暂存或换向。
2. **选定承载面与前端适配**：仅当用户明确要求为大型角色卡做脑暴、总设计案或进度画板时才在此梳理卡型与范围，定清后立即转交 `$tavern-card-builder` 沿共享[可增删大纲](../worldbook-design-and-writing/references/first-card-outline.md)推进。区分角色卡、独立前端、同层前端、嵌入式界面、通用 Vibe Code 与混合项目，按 [frontend-fit.md](references/frontend-fit.md) 记录适配等级、理由与降级方案；若评为不推荐须直白劝退，用户坚持时记 `driverOverride: true` 并保留原型与真机双关卡。
3. **可选 Soul 三席联席（[soul-ensemble.md](references/soul-ensemble.md)，同一 Agent 三种审查镜头）**：
   - `[阿瞳]：`核对项目定位、核心价值与是否跑偏；
   - `[MTTT.sir]：`核查技术、状态、交互门禁与证据缺口；
   - `[强尼·银手]：`审查视觉层级、动效目的与前端适配，直言缺陷并指向修法；
   - `[本轮收束]：`汇总更新单一四态决策账本。
4. **冻结首版四象限（[first-version-contract.md](references/first-version-contract.md)）**：拆清 `Core Spine`（核心骨架）、`First Playable`（首个闭环可玩版，写明入口、核心循环、状态源、失败路径、交付物与验收证据，禁用“以后再说”掩盖缺口）、`Growth Tracks`（后续迭代）与 `Parking Lot`（暂存池）。
5. **选定蓝图体量并建立交接文档（[blueprint-scaling.md](references/blueprint-scaling.md)，三选一，拒绝覆盖既有文件）**：`single-blueprint`（单总案 + 单蓝图 + `NEXT.md`）、`blueprint-set`（总案 + 索引 + ≤5 领域蓝图 + `NEXT.md`）、`program-blueprint-set`（巨型重制，≤3 层、≤9 直属子蓝图，按需提取不建空壳），无需生成额外的 `.tavernweave/` 合规 JSON 文件。

## 3. 批准门禁、防分形执行与进度画板

- **设计确认门**：脑暴收尾交付总设计、蓝图、待定项与验收计划并复述修改范围；收到“按这份大纲开始制作”等明确执行许可后才落盘首版文件（该许可不涵盖安装/卸载、付费 API、外部发布、Git 提交推送、部署、删历史材料或改全局规则）。
- **防递归膨胀执行（[anti-fractal-execution.md](references/anti-fractal-execution.md)、[autonomy-and-gates.md](references/autonomy-and-gates.md)）**：① 每次仅激活一个阶段并写明输入、输出、边界与退出证据；② `runtimePersistentBlueprintBudget` 固定为 `0`（严禁执行期自行增设持久子蓝图）；③ 仅当出现可观察报错或阻塞证据时，允许挂接一层不扩范围、不改完成分母的临时问题支线，解决或确认受阻后立即关闭回退父步（确已演变为独立交付域时停步提交 `rescope proposal` 待批）；④ 每阶段凭实据过门后先更新 `NEXT.md` 再推进；⑤ 首版跑通后带用户试用、完成一轮目标明确的修订复测，停在驾驶员验收，不自动滑入 `Growth Tracks`。
- **项目进度画板（[progress-board.md](references/progress-board.md)）**：先恢复既有总案、蓝图与 `NEXT.md`（唯一续接指针），不在旧工程另立第二套进度源；实现与验收百分比按已确认范围与权重分开计算（范围未定不显示百分比，`100%` 不替代真机与人工验收）；通过 `tw-progress-scope` 与 `tw-progress-state` 块及 `init-sources / source-plan / sync-sources` 同步，标记或版本异常先修源文档，不手改 JSON 硬凑通过。

## 4. 实施技能分派与交付清单

- **专项交接**：角色卡总创作交 `$tavern-card-builder`；独立世界书规划与原生/模板/局部混合选型交 `$worldbook-design-and-writing`；缺酒馆运行上下文时按需读 [sillytavern-runtime-foundations.md](../consult-tavernweave-library/references/sillytavern-runtime-foundations.md)（已有完整上下文不重复读，无关项目不加载）；世界因果与有向通行按需读[世界机制与场景](../tavern-card-builder/references/world-mechanics-and-scenarios.md)；精确接口查 `$sillytavern-api-reference`；内嵌界面交 `$sillytavern-embedded-ui`（通用前端按馆藏路由并统一执行[前端设计质量标准](../consult-tavernweave-library/references/frontend-design-quality.md)）；真机运行验证交 `$sillytavern-runtime-debug`。
- **交付返回项**：① 项目类型、推荐承载面与不适配提示；② 三席点评与 `[本轮收束]`（联席模式）；③ 四态决策账本与剩余讨论轮次；④ `Core Spine / First Playable / Growth Tracks / Parking Lot`；⑤ 蓝图档位、权威路径、当前阶段、持久预算与临时支线状态；⑥ 旧作复用账本；⑦ 已有静态/自动/真机/人工证据；⑧ 下一道门与单句续接指令（使用画板时附来源版本、计算范围与保存回执）。
