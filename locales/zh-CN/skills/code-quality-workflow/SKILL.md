---
name: code-quality-workflow
description: "面向软件仓库与角色卡工程的证据驱动代码质量工作流，涵盖定向代码审查、全量审查、架构审查、重构关口裁定、授权范围内的最小补丁实施与回归验证。纯审查或清理筛查请求全程保持只读并完整保留覆盖缺口；Soul 人格仅改变表达口吻，不改变审查职责与权限。"
---

# 证据驱动代码质量与架构审查工作流

<!-- tw-guidance-entry:begin -->
## 通用沟通规则

遵循 [TW 大白话与用户引导规则](../consult-tavernweave-library/references/communication-and-guidance.md)：术语首次出现时说明含义，沿用用户选定的新人/入门/熟练/老手挡位，各挡位均需讲清必要改动与故障。Soul 与文本精修模式不会关闭此基线。
<!-- tw-guidance-entry:end -->

<!-- tw-plugin-runtime-entry:begin -->
## 插件运行环境

通过插件、云端宿主或远程机器运行本技能时，先阅读[插件执行约定](../consult-tavernweave-library/references/plugin-runtime.md)，执行宿主特定命令前先核查宿主、工具与持久化能力，保持本技能的职责、授权与验收边界。
<!-- tw-plugin-runtime-entry:end -->

执行获批写入前通过 `$consult-tavernweave-library` 的 `code-quality-workflow` 路线加载 A0 并记录回执；收尾阶段若验收范围反复外溢，按[收尾模式](references/finish-mode.md)锁定单一可观察问题与明确退出条件。

统一按五态状态机推进（范围明确的单点任务跳过 `SWEEP`；纯分析请求在只读态结束后即停，绝不把“帮我看看哪里能精简”当成改代码许可）：

```text
AUDIT -> SWEEP -> GATE -> CHANGE -> VERIFY
  |        |        |        |         |
  +--------+--------+--------+---------+--> REPORT / STOP
```

## 1. 核心约束与请求分流

1. **最简最小原则**：优先选改动文件最少、零新增抽象与零新增依赖的可维护方案；未获明确修改授权前全程停在只读 `AUDIT / SWEEP`。
2. **单点授权与重写熔断**：`fix / apply / implement` 仅授权点名的具体问题，动刀前必过 `GATE`，严禁夹带全文件格式化、依赖升级、重命名或顺手重构；若判定需推倒重写，立即输出 `Rewrite Requires Approval` 并附独立方案停步待批，本轮绝不开写。
3. **如实保留缺口**：无法运行的检查与尚未证伪的删除风险一律记入剩余风险，证据不足时不下肯定结论。

| 直接口令 / 请求类型 | 执行模式与起点 | 允许产出 |
| --- | --- | --- |
| 定向审查代码、Diff 或排查精简点（无批准补丁） | `AUDIT` | 只读问题清单、验证缺口与关口建议 |
| `全量审查` | `AUDIT -> SWEEP`（`full-scan` / `general`） | 全仓分批覆盖台账与去重合并只读报告 |
| `架构审查` | `AUDIT -> SWEEP`（`architecture-hotspot-scan` / `architecture`） | 核心边界与关键链路只读架构报告 |
| `全量架构审查` | `AUDIT -> SWEEP`（`full-scan` / `architecture`） | 全仓软件/卡片/混合架构完整只读报告 |
| 修复已批准的具体缺陷 / 判定是否重构 | `AUDIT -> GATE [-> CHANGE -> VERIFY]` | 单模块关口裁定及授权预算内的受控补丁 |

架构审查细则见[架构审查指南](references/architecture-review.md)。上述审查口令不自动激活 Soul；若配合 Soul 使用，开头最多 3 条摘要绝不截断下方的完整发现清单。全量审查须先列完整路径清单再分批推进，如实区分“已审 / 部分已审 / 未读 / 排除及理由”，严禁把热点抽查冒充全仓审毕。

## 2. 五态执行规程

### 状态 1：审计（`AUDIT`，只读）
核清目标、纳入/排除范围、契约、测试与调用链，按优先级排查：① 正确性、丢数据、安全、崩溃、契约违背、状态失步与回归；② 测试缺口与真实可达边界；③ 有实据支撑的冗余死代码、过度分层、重复状态与兼容债。每项发现必须附测试、日志、复现、指标或源码冲突依据（“代码不好看”不算证据），按 `P0`～`P3` 分级并归入：`Must Fix Now`、`Refactor Signals`、`Slimming Opportunities`、`Do Not Touch Yet`、`Verification Gates`、`Optimization Eligibility`（分级与删码安全标准见[审计与扫描指南](references/audit-and-sweep.md)）。

### 状态 2：批量扫描（`SWEEP`，只读）
记录扫描模式（`full-scan` / `new-component-scan` / `diff-regression-scan` / `architecture-hotspot-scan`）、工作树快照与范围清单（影响契约的配置、清单、锁文件与迁移一并纳入，排除构建/第三方产物须注明理由并回查维护源）。按模块分派只读子任务后，由主控统一定级、核对覆盖率并用脚本确定性去重合并：

```powershell
python <skill-root>/scripts/merge_audit_reports.py reports --format markdown
```

除非用户明确要求批量方案，否则每次最多挑 1 个候选项送入 `GATE`，严禁整批直接推入 `CHANGE`。

### 状态 3：关口裁定（`GATE`）
每个模块单选一项结构判断（`No Refactor` / `Local Fix` / `Refactor Backlog` / `Rewrite Candidate`）与一项执行决策：
- `Reject Optimization`：收益不足或风险过高，不改；
- `Local Fix Only`：单条行为路径，限 1～2 个文件、目标改动 `< 80` 行；
- `Staged Refactor`：每阶段限单一模块边界、目标改动 `< 200` 行，对外行为不变并写明回滚步骤；
- `Rewrite Requires Approval`：不写补丁，提交重写方案停步待批。

放行进入 `CHANGE` 前须齐备：实据、行为契约、最小下一步、允许/禁止触碰文件清单、行数预算、改前基线、验证项、删除安全性核查、停步回滚条件及用户对当前范围的明确授权（阈值细则见[关口决策、改动与验证指南](references/gate-change-verify.md)）。

### 状态 4：最小改动（`CHANGE`）
先跑最小改前基线检查；仅在锁定文件与行为契约内实施最小修改（删代码前查清静态/动态引用、路由、配置开关、注册表、导出、测试、迁移与生成源）；随后用匹配预设校验补丁范围（终检必须使用包含已暂存、未暂存与未跟踪文件的完整默认视图，不得用 `--staged` 或 `--no-untracked` 缩减视图充当终检达标）：

```powershell
python <skill-root>/scripts/check_patch_scope.py --preset local-fix --fail-on-warning
python <skill-root>/scripts/check_patch_scope.py --preset staged-refactor --fail-on-warning
```

一旦根因、契约或所需文件超出原定边界，立即停手退回 `GATE`。

### 状态 5：回归验证（`VERIFY`）
重跑改前基线与针对性回归测试 → 执行必需的构建/类型/静态/运行检查 → 按 `AUDIT` 标准复审最终 `git diff` → 重跑完整视图 `check_patch_scope.py` 并区分既有旧错与本次引入错误。若结果劣于基线则缩减或回滚；根因不明退回 `AUDIT`；涉及架构变更退回 `GATE`；需扩权或重写则停步。

## 3. 交付报告结构与随附资源

先讲清问题对项目或玩家的实际影响，再给证据、修法与验证结果（文本精修模式不得删减任何发现、证据、等级或未验证缺口）：

- **只读审查必含字段**：`Routing Decision`、`Findings`、`Refactor or Slimming Signals`、`Do Not Touch Yet`、`Verification Gaps`、`Gate Recommendation`、`Residual Risk`。
- **获批修改必含字段**：`Evidence and Gate Decision`、`Behavior Contract`、`Authorized Scope and Patch Budget`、`Pre-change Baseline`、`Change Summary`、`Verification Results`、`Final Scope Check`、`Residual Risk or Stop Reason`。
- 随附资源：[审计与扫描指南](references/audit-and-sweep.md)、[关口决策、改动与验证指南](references/gate-change-verify.md)、`scripts/merge_audit_reports.py`、`scripts/check_patch_scope.py`（自测命令：`python -m unittest discover -s tests -v`）。
