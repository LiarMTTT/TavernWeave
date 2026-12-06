# 角色卡类型与运行时依赖

需核对单轮对话在酒馆内的组装与执行顺序时，先查阅 [SillyTavern 运行基础](../../consult-tavernweave-library/references/sillytavern-runtime-foundations.md)中的对应章节。世界书采用纯原生、条件模板还是局部混用，独立于角色卡主类型。

## 目录

1. 类型判定依据
2. 三种主类型与能力标记
3. 成卡通用核心与组件矩阵
4. 旧版无 Zod 变量卡兼容处理
5. 六类运行时依赖
6. `mvu_zod` 依赖链路拆解
7. 依赖台账字段
8. 交付说明要点

## 1. 类型判定依据

依据实际源文件与卡包内嵌载荷判定卡型，不凭卡片标题或脚本命名猜测：
- 卡包规范版本（`chara` / `ccv3`）与传统提示词字段；
- 变量初始化、更新补丁、指令方言与 Zod Schema 注册代码；
- `data.extensions.regex_scripts` 与 `data.extensions.tavern_helper.scripts`；
- 内嵌 HTML 界面、EJS 模板、绑定世界书与远程 CDN 导入语句；
- 工程 `card.json`、`worldbook/manifest.json` 及 `kits/` 固化清单。

检查与编辑期间原样保留未知扩展字段。

## 2. 三种主类型与能力标记

每张卡判定一个主类型，并按实际用到的机制附加能力标记：

| 主类型 | 判定依据 |
|---|---|
| `text` | 仅使用叙事正文、世界书与提示词规则，无持久化变量运行时。 |
| `mvu_zod` | 使用受本卡专属 Zod Schema 校验的持久化 MVU 状态，且注册逻辑与加载脚本已随卡内嵌。 |
| `hybrid` | 两套及以上独立的持久化状态系统并列运行。 |

`unknown` 仅用于前期方案尚未敲定时的临时记录。带美化正则或辅助界面的纯文字卡仍为 `text`；同时挂载界面、正则与脚本的常规 MVU 卡仍为 `mvu_zod`，组件数量多不构成 `hybrid`。单核心角色与多核心角色属于内容结构维度（见[世界书整合与路由](lorebook-and-prompts.md)），不影响运行时主类型。

常用能力标记：`regex`、`tavern_helper`、`remote_loader`、`regional_loaders`、`embedded_ui`、`ejs`、`external_extension`、`extra_update_model`。

<a id="3-shared-core-and-component-architecture"></a>

## 3. 成卡通用核心与组件矩阵

所有可玩成卡（含 `hybrid`）均须具备可用开场白与含实质内容的绑定世界书。开场白可采用纯文本、开场界面或两者结合；能正常进入游玩的开场界面即满足开场要求，无需额外附一份纯文本副本，且开场呈现形式既不改变主卡型，也不决定后续回合是否使用前端界面。

空白开场字段、无法进入对话的纯装饰外壳或空壳世界书均不满足成卡条件。开场载体与模型上下文投递边界见[开场策略](opening-strategies.md#3-custom-opening-pages)。

| 组件面 | `text` | `mvu_zod` | `hybrid` |
|---|---|---|---|
| 开场白与备选分支 | 提供可介入的起始处境 | 各分支起始处境与对应初始 `stat_data` 一致 | 与各套并列状态源的起始值同时一致 |
| 世界书 | 承载角色、世界与演绎规则 | 除角色与世界外，承载 `[InitVar]`、状态投影、更新规则与输出格式 | 标明各条目归属的状态系统与接收模型 |
| 持久化状态 | 靠上下文或纯文本尾块承接；开场页与正则尾标均无需引入 MVU | 使用本卡 Zod Schema 约束的持久化 MVU 状态 | 为每个字段指定唯一权威写入系统 |
| 正则与助手脚本 | 仅纳入所选展示功能必需项 | 内嵌 MVU 运行时加载脚本、Schema 注册与 `mvu-regex` 基础清理规则（及可选 `mvu-fold` 折叠或 `mvu-hide` 静默隐藏） | 明确各脚本归属系统与清理时机 |
| 界面与媒体 | 可选 | 可选（按卡片需求定制只读状态栏或面板） | 明确跨系统读写边界 |

## 4. 旧版无 Zod 变量卡兼容处理

接手不含 Zod Schema 的早期 MVU 卡时，如实记录为旧版 MVU 并指出缺少 Zod 校验，不强标为 `mvu_zod` 或 `hybrid`。局部修文不强制升级运行时；仅在作者明确要求升级时才接入新套件，并在项目权威记录中如实保留旧版无 Zod 状态说明。

## 5. 六类运行时依赖

| 依赖类别 | 含义 | 处理要求 |
|---|---|---|
| `host_required` | 卡包自身无法携带的宿主扩展（如酒馆助手） | 在交付说明中列明需安装的扩展与首次导入放行项 |
| `embedded_required` | 必须随卡内嵌的 Schema、局部正则、角色脚本与绑定世界书 | 缺失、开关违背契约或导出回读丢失时直接阻断打包 |
| `remote_runtime` | 运行时从固定版本 jsDelivr CDN 镜像（`testingcf.jsdelivr.net` / `cdn.jsdelivr.net`）拉取的模块 | 写明双镜像回退与超时重试行为，不要求玩家本机执行 `npm install` |
| `regional_alternative` | 旧卡内嵌的国内/全球等效加载脚本组 | 保留原卡声明的备选组与单活启用规则 |
| `optional` | 缺失时可平滑降级的非核心增强 | 说明降级表现，不阻断核心对话 |
| `development_only` | 作者本机离线校验用的 Node、Python 测试脚本或本地 `zod` 包 | 不写入面向玩家的安装说明 |

## 6. `mvu_zod` 依赖链路拆解

逐环区分职责：
- 卡内 `scripts/schema.js` → `embedded_required`（导出时内联进运行时脚本）；
- 随卡内嵌的 MVU 运行时脚本（新工程采用带双镜像回退的 `mvu-runtime` 套件，旧卡可能带双区域脚本）→ `embedded_required` / `regional_alternative`；
- 运行时拉取的固定版本 MagVarUpdate 与 Zod 产物 → `remote_runtime`；
- 宿主端执行角色脚本的酒馆助手扩展 → `host_required`；
- 作者端校验 `state-cases.json` 用的本地 `zod` → `development_only`。

## 7. 依赖台账字段

盘点复杂卡片时记录：`id`、`role`、`class`、`required`、`sourceOwner`、`evidence`、`delivery`、`enabledPolicy`、`region`、`versionOrRef`、`fallback`、`failureMode` 与 `validationOwner`，完整覆盖以下执行链：

```text
宿主酒馆助手 -> 卡内 MVU 运行时脚本 -> 远程 MVU/Zod 镜像包
            -> 卡内 createSchema(z) -> 保留根级校验注册
            -> 变量更新规则 -> 局部正则与状态栏只读消费
```

## 8. 交付说明要点

打包或交接前简明列出：主类型与能力标记、已核实内嵌进卡包的组件、玩家端需开启的宿主扩展与首次导入确认项、远程镜像回退机制，以及开场白与世界书就绪状态。
