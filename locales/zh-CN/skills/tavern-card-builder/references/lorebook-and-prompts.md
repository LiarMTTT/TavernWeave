# 世界书整合与接收方路由

## 目录

1. 整卡整合边界
2. 核心角色蓝绿灯策略
3. 扫描窗口与状态衔接
4. 接收方路由（`[mvu_plot]` 与 `[mvu_update]`）
5. 条件式 CoT 模块与预设拼接
6. 成对配置与共享条目分流
7. 核验边界

## 1. 整卡整合边界

可玩的 `text`、`mvu_zod` 与 `hybrid` 角色卡均须包含可用开场白与绑定世界书。新建工程将角色档案、世界规则与状态协议统一放入世界书，传统提示词字段留空；维护旧卡时保留仍在生效的传统字段，获批后再做迁移。

单本世界书的条目切分、加载机制与正文规范归 [worldbook-design-and-writing](../../worldbook-design-and-writing/SKILL.md) 负责（见[范围与规模](../../worldbook-design-and-writing/references/planning-and-loading.md#1-scope-size-and-authority)、[原生加载基线](../../worldbook-design-and-writing/references/planning-and-loading.md#3-native-foundations-and-preserved-tw-policy)与[写作规范](../../worldbook-design-and-writing/references/writing-contracts.md)）。全卡共用同一份内容结构图，不并行维护两套目录方案。

<a id="model-facing-body-and-processed-source"></a>

### 给模型看的正文与源文本处理

参照[给模型看的正文与维护记录分离](../../worldbook-design-and-writing/references/writing-contracts.md#model-facing-body-and-processed-source)，区分原始维护文件、模板求值过程与最终进入模型请求的文本：保留运行必需的宏与条件语法，将设计说明与修改记录留在正文之外。

## 2. 核心角色蓝绿灯策略

独立统计卡内**核心角色**人数（与 `text` / `mvu_zod` / `hybrid` 卡型无关）。同一名主角即便按外貌、过往、语音拆成多条档案，仍属单核心角色卡；功能性配角不改变核心角色计数。

| 核心角色结构 | 激活基线 |
|---|---|
| 单核心角色 | 该角色的全部档案条目统一设为蓝灯常驻（`constant: true`）。 |
| 多核心角色 | 设 1 条简明蓝灯常驻人物速览（`constant: true`），各角色的详细档案设为绿灯关键词激活（`constant: false`）。 |

公共世界通则、变量四件套与地点条目按各自职责独立选择激活方式，遵循“一条负责一档”（非确有必要不用 `xx与xx` 拼接命名），不因多角色卡就将整本世界书全部改成绿灯。蓝灯人物速览与各绿灯单人详档之间保留基础身份与关系摘要重叠属于必要兜底设计（绿灯只匹配近 2 楼对话，不会因蓝灯速览出现角色名字就在同轮链式唤醒详档）；同层绿灯详档之间则互不重复。

### 扫描深度、防递归与纠偏条目

沿用[原生加载基线](../../worldbook-design-and-writing/references/planning-and-loading.md#3-native-foundations-and-preserved-tw-policy)：有效关键词扫描深度 `scan_depth = 2`，双向关闭原生递归。修改旧卡时保留原卡已验证有效的注入位置与 `order`。仅当按[演绎审查与纠偏](character-review-and-correction.md)确认存在具体顽固误读、且直接改主档案不如单列简短补充清晰时，才增设纠偏条目。

## 3. 扫描窗口与状态衔接

首次登场、跨轮延续（未重复呼名）、离场与同名消歧按[规划与加载](../../worldbook-design-and-writing/references/planning-and-loading.md#3-native-foundations-and-preserved-tw-policy)处理。持久化字段由[变量系统](variable-systems.md)统一定义；按状态切换角色态度时参照[角色阶段](character-stages.md)，注意若外层绿灯条目未在近 2 楼命中关键词，内部阶段判断不会执行。

## 4. 接收方路由（`[mvu_plot]` 与 `[mvu_update]`）

在支持额外调用变量更新模型的分步模式下，明确每条开启条目的接收对象：
- **同次生成模式**：单次请求同时读取剧情上下文与变量更新规则。
- **分步模式 · 剧情模型**：接收无前缀共享条目与 `[mvu_plot]` 条目，过滤 `[mvu_update]` 条目。
- **分步模式 · 更新模型**：接收无前缀共享条目（含 `变量列表` 当前状态投影）与 `[mvu_update]` 条目，过滤 `[mvu_plot]` 条目。

路由前缀仅在条目已正常激活后筛选接收方，不能替代启用开关、绿灯关键词或注入深度。同一条目不可混标两个前缀；叙述者可见的共享设定仍须写清[角色知情边界](../../worldbook-design-and-writing/references/writing-contracts.md#4-facts-knowledge-and-degrees-of-awareness)。

## 5. 条件式 CoT 模块与预设拼接

仅当特定场景需要额外推理步骤时才在世界书中配置条件式 CoT 模块，逐块声明单一职责、对应预设主 CoT 阶段、稳定规则 ID、激活/跳过条件、接收模型与输出边界：

```text
preset main CoT phase
+ always-on card increment for that phase
+ currently activated conditional modules
```

不在世界书条目中重复抄录整套预设 CoT，也不在条件模块里打乱主阶段顺序。按规则 ID 去重并保持固定依赖排序；若环境不支持动态拼接，由同一份维护源生成平铺回退稿，不手工双份维护。详见[自定义 CoT 设计与编写](cot-design-and-authoring.md)。

## 6. 成对配置与共享条目分流

正文与配置成对维护见[成对配置与分层验证](../../worldbook-design-and-writing/references/planning-and-loading.md#7-pair-validate-and-deliver-the-changed-scope)，封包交由 `$sillytavern-card-pipeline` 处理。分步模式下无前缀共享条目会同时进入剧情与更新两次请求，仅某一方需要的规则应标明 `[mvu_plot]` 或 `[mvu_update]`。常规写卡无需估算或汇报 Token 预算；仅在排查超大卡上下文溢出或受托执行性能审计时才调用 `$sillytavern-rolecard-performance`。

## 7. 核验边界

结合整卡[验证](validation.md)检查核心角色激活策略、接收方清单以及开场与初值的一致性，将静态源码核查、真机请求抓包与多轮试玩表现分开记录。
