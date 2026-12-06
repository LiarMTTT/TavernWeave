# 方法来源与适用边界

本附录供核查设计依据或规划可选行为对照时按需查阅，日常编写世界书条目无需通读。下列外部资料核对日期为 **2026-10-15**。

这些资料用于解释条目切分、专名界定与对照测试的工程思路，不代表本技能包经过了论文同款实验背书；文中的角色卡场景均为作者编写的教学示例（涵盖街角花店、榆冠桥梁等原创场景，以及《春物》《斗罗大陆 1》等非商业同人教学拆解），而非论文评测基准或私卡搬运。

<a id="1-writing-organization-and-terminology"></a>

## 1. 写作结构、分类与术语边界

| 原始资料与核查章节 | 本仓库中的具体用途 | 适用边界 |
|---|---|---|
| [Google Technical Writing: Documents](https://developers.google.com/tech-writing/one/documents) | [规划 §1–2](planning-and-loading.md#1-scope-size-and-authority) 与 [写作 §2](writing-contracts.md#2-define-the-concept-and-its-useful-limits)：围绕接收端需要做的判断组织内容。 | 借鉴面向读者的信息组织方式，不要求把角色卡文学描写改成说明书腔。 |
| [EARS, author's guide](https://alistairmavin.com/ears/) | [写作 §1 与 §3](writing-contracts.md#1-know-what-a-sentence-does)（含史莱克招生规则）：区分持续状态、触发事件与允许响应。 | 用于排查漏写的触发条件，不强制套用固定句式或一条只写一句话。 |
| [NASA Appendix C: How to Write a Good Requirement](https://www.nasa.gov/reference/appendix-c-how-to-write-a-good-requirement/) | [写作 §1](writing-contracts.md#1-know-what-a-sentence-does) 与[语义守恒](writing-contracts.md#6-semantic-invariants)：核对主体、模态力度与可验证边界。 | 不照搬工程文档“禁用否定句”的偏好；酒馆世界书保留必要的排除项、传闻与留白。 |
| [Anthropic prompting best practices](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices) | [提示词规格](../../orchestrate-project-blueprint/references/prompt-spec-contract.md)与[写作 §5](writing-contracts.md#5-structured-prose-and-processing-boundaries)。 | 厂商建议仅作参考起点，不转化为跨模型强制的 XML 标签或示例数量配额。 |
| [Effective context engineering for AI agents](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents) | [规划 §2 与 §6](planning-and-loading.md#2-joint-planning) 及[世界书输出预算](../../sillytavern-rolecard-performance/references/worldbook-output-budget.md)。 | 说明在有限预算下按需选取上下文，不代表条目越短越好。 |
| [DITA 1.3: The topic as the basic unit of information](https://dita-lang.org/1.3/dita/archspec/base/topicdefined) | [规划 §2](planning-and-loading.md#2-joint-planning) 与[招生规则及隐秘身份示例](examples.md#2-admission-rules-and-a-secret)。 | 借鉴按单一完整职责聚合规则与例外的思路，无需引入 XML 体系。 |
| [NN/g: Taxonomy 101](https://www.nngroup.com/articles/taxonomy-101/) | [规划 §2](planning-and-loading.md#2-joint-planning) 与[类型化目标表](../../sillytavern-database-rolecards/references/worldbook-target-state-contract.md)。 | 区分作者目录分组与运行时关键词/目标激活。 |
| [Diátaxis: Reference](https://diataxis.fr/reference/) | 拆分[写作规范](writing-contracts.md)、[实例集](examples.md)与[行为验证](behavioral-validation.md)。 | 将深层参考按需外置，避免挤占日常操作说明。 |
| [W3C SKOS Primer](https://www.w3.org/TR/skos-primer/) | [写作 §2](writing-contracts.md#2-define-the-concept-and-its-useful-limits) 与[同名消歧](examples.md#6-one-label-two-local-meanings)。 | 区分名称标签与卡内具体定义，无需任何 RDF/URI 工具。 |

<a id="2-research-that-motivates-optional-comparisons"></a>

## 2. 启发可选行为对照的研究资料

| 研究论文与核查范围 | 本技能中的对照设计 | 不成立的过度推论 |
|---|---|---|
| [Jiang et al., How Can We Know What Language Models Know?](https://aclanthology.org/2020.tacl-1.28/) | [对照 A](behavioral-validation.md#2-对照-a等义措辞与边界值)：检验等义规则措辞在阈值边界上的表现。 | 预训练知识探测不同于虚构规则执行，不存在跨所有模型通用的唯一最优同义词。 |
| [Zheng et al., Take a Step Back](https://arxiv.org/abs/2310.06117) | [对照 B](behavioral-validation.md#3-对照-b卡内专名释义与概念前置)：对比裸专名、完整规则与概念前置表述（非论文的两步生成流程）。 | 不增加额外推理调用，也不保证概念前置写法在所有场景下更优。 |
| [Liu et al., Lost in the Middle](https://arxiv.org/abs/2307.03172) | [对照 C](behavioral-validation.md#4-对照-c条目位置与上下文长度)：在真实组装输入中变换规则包位置。 | 不能由此断定所有模型都呈 U 型遗忘、宿主 `order` 等于注意力权重或所有规则都该放 `@D0`。 |
| [Anthropic: Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents) | [结果记录](behavioral-validation.md#5-结果记录与证据分级)与[隔离运行检查](../../sillytavern-runtime-debug/references/worldbook-isolated-runtime-checks.md)。 | 区分静态夹具、投递核验、随机模型试跑与作者验收。 |

## 3. 宿主文档与协作边界

原生激活参阅 [SillyTavern World Info](https://docs.sillytavern.app/usage/core-concepts/worldinfo/)，模板扩展参阅 `ST-Prompt-Template` [功能说明](https://github.com/zonde306/ST-Prompt-Template/blob/main/docs/features.md)与[参考手册](https://github.com/zonde306/ST-Prompt-Template/blob/main/docs/reference.md)，具体安装版本能力以[版本核验](../../sillytavern-api-reference/references/worldbook-version-verification.md)为准。整卡[世界观设计](../../tavern-card-builder/references/worldbuilding-design.md)、[提示词路由](../../tavern-card-builder/references/lorebook-and-prompts.md)、[变量系统](../../tavern-card-builder/references/variable-systems.md)与[运行基础](../../consult-tavernweave-library/references/sillytavern-runtime-foundations.md)保持各自职责范围。
