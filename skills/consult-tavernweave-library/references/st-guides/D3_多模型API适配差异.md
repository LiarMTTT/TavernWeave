# 多模型 API 适配差异参考手册

> 文档版本：v1.0.0 ｜ 最后更新：2026-07-14

> **TW 专项复核 · 2026-12-15**　首次接入先看第 9 节，再查本机的请求路径。下文的 2026 年 6 月矩阵保留当时的模型和 ST 1.14.0 行为。当前核验覆盖 ST 1.19.1 的 Claude 与 Google 请求转换、Anthropic 官方型号状态。第三方转发、账户权限与实际调用需另验。

## SillyTavern 多后端接入 · 参数支持矩阵 · 避坑速查

> **适用对象**：在 SillyTavern 中对接 Anthropic / Google Gemini / OpenAI / Mistral 等云端 API 的卡作者与集成者。
>
> **置信度说明**：本手册采用「三级 + 依据类型」双轴标注，完整规则见下方〈0 置信度分级体系〉。

---

## 目录

0. [置信度分级体系（全手册适用）](#0-置信度分级体系全手册适用)
1. [两大范式：Chat Completion vs Text Completion](#1-两大范式chat-completion-vs-text-completion)
2. [ST 请求流架构与关键文件](#2-st-请求流架构与关键文件)
3. [Chat Completion 核心参数支持矩阵](#3-chat-completion-核心参数支持矩阵)
4. [Claude (Anthropic) 专有参数与行为](#4-claude-anthropic-专有参数与行为)
5. [Google Gemini 专有参数与行为](#5-google-gemini-专有参数与行为)
6. [OpenAI (GPT-4o / o 系列) 专有参数](#6-openai-gpt-4o--o-系列专有参数)
7. [Prompt Post-Processing 五种模式](#7-prompt-post-processing-五种模式)
8. [System Prompt 与 Prefill 处理差异](#8-system-prompt-与-prefill-处理差异)
9. [Claude 型号与请求适配](#9-claude-型号与请求适配)
10. [Anthropic Prompt Caching 完整配置](#10-anthropic-prompt-caching-完整配置)
11. [高频避坑清单（TOP 10）](#11-高频避坑清单top-10)
12. [请求示例](#12-请求示例)
13. [悬而未决：需真机验证的问题](#13-悬而未决需真机验证的问题)

---

## 0 置信度分级体系（全手册适用）

> **历史资料**　原稿采集于 2026-06-28，主要参考 ST 1.14.0 与当时的提供商文档。保留旧版排障依据，以下标有 2026-12-15 的段落另行回源。

每条结论采用 **置信度等级 + 依据类型** 双轴标注。

### 0.1 置信度三级

| 级别 | 含义 | 判定标准 |
|---|---|---|
| **high** | 已坐实，可直接施工 | 有运行时证据（真机实测 / 读到运行时实现源码 / 生产卡验证）；结论是源码/文档的直接事实而非下游推导；不在悬案清单 |
| **medium** | 待验证，施工前须实测 | 强制二选一子标签：`medium·单源孤证`（单一来源、无第二源、无实测）/ `medium·推导未验证`（源码或逻辑推导成立但未跑通，须随附真机验证路径）|
| **low** | 孤证无源，禁止据此施工 | 零来源猜测 / 纯历史快照（须标年份 + 窄缩适用范围）|

### 0.2 依据类型标签（与置信度正交，强制标注）

`[运行时源码]`、`[真机]`、`[文档·多源]`、`[文档·单源]`、`[社区]`、`[推断]`、`[历史孤证:年份]`、`[无源·待考]`

### 0.3 两条铁规

1. **「从源码事实再推一步」的下游推导，即使源码本身已直读，该推导结论最高只能 `medium·推导未验证`**——除非已真机验证；源码内部事实仍标 `high [运行时源码]`。
2. **节级标注 = 节内条目下确界**——禁止整节标 high 却内含悬案条目；冲突即在节内局部降级。正文断言凡命中悬案章（本手册第13章 U 系列）的，置信度不得高于该悬案对应级别，并交叉引用。

---

## 1 两大范式：Chat Completion vs Text Completion

### 核心结论

ST 接入 AI 后端的两条根本路径，决定 prompt 构建、参数可用集、tokenizer 选择方式均不同。所有云 API（Anthropic、Google、OpenAI、Mistral）走 Chat Completion；本地后端（KoboldCpp、llama.cpp、Oobabooga、TabbyAPI）通常走 Text Completion。

来源：docs.sillytavern.app Advanced Formatting ｜ 适用版本：ST v1.12.x+ ｜ 置信度：high `[文档·多源]`

| 维度 | Chat Completion | Text Completion |
|---|---|---|
| 数据结构 | Role-based 消息数组 `[{role, content}, ...]` | 单一连续字符串 |
| Prompt 构建 | Prompt Manager（ST 界面拖拽） | Advanced Formatting + Context Template + Instruct Mode |
| Tokenizer | 自动匹配（由后端返回） | 需手动选择或自动派生（仅 llama.cpp/KoboldCpp 支持 hash 匹配） |
| 主要适用 | OpenAI / Claude / Gemini / Mistral 等云 API | KoboldCpp / Oobabooga / llama.cpp / TabbyAPI 等本地后端 |
| System Prompt | 由 provider 原生支持（Claude/Gemini），或合并进 user 消息 | 手动构建 story string + system sequence |
| Stop Strings | `stop_sequences`（Claude）/ `stop`（OAI）等 | 模板前缀序列自动充当 stop |

### 避坑

- Text Completion 的 Instruct Mode 模板与 Chat Completion 的 Prompt Manager **互斥**，切换后端时须确认激活了正确的 prompt 构建路径。
- 同一角色卡在两种模式下格式体验差异极大，勿混用。

---

## 2 ST 请求流架构与关键文件

### 核心结论

ST Chat Completion 请求的完整链路（高层概览）：

```
用户消息
  → public/scripts/openai.js           前端请求构建、参数收集
  → POST /api/backends/chat-completions
  → src/endpoints/backends/chat-completions.js   后端路由 + 各 provider 分发
  → src/prompt-converters.js           格式转换（Claude / Google / Cohere 等）
  → 各 provider API（Anthropic / Google / OpenAI 等）
```

来源：ST staging 源码 `chat-completions.js` ｜ 适用版本：ST 1.14.x–1.16.x ｜ 置信度：high `[运行时源码]`

### 关键函数速查

| 文件 | 函数 | 职责 |
|---|---|---|
| `chat-completions.js` | `sendClaudeRequest()` | Anthropic API 请求发送、参数组装 |
| `chat-completions.js` | `sendGoogleRequest()` | Gemini API 请求发送 |
| `prompt-converters.js` | `convertClaudeMessages()` | 消息数组 → Claude `system` + `messages` 格式 |
| `prompt-converters.js` | `convertGooglePrompt()` | 消息数组 → Gemini `contents` + `systemInstruction` 格式 |
| `prompt-converters.js` | `convertCohereMessages()` | 消息数组 → Cohere 格式 |

---

## 3 Chat Completion 核心参数支持矩阵

### 核心结论

各 provider 对 Chat Completion 通用参数的实际支持差异显著，不可假定参数可跨 provider 通用。

来源：ST v1.14.0 源码 + Anthropic/Google/OpenAI 文档 ｜ 适用版本：ST 1.14.x / API 2026-06 ｜ 置信度：`medium·单源孤证`（矩阵整体；各单元格独立标注见下）`[运行时源码 + 文档·多源]`

> **版本范围**　矩阵仅供还原 1.14.0 项目。ST 1.19.1 直连适配的分支见第 9 节。其他版本按对应发行源码核实。

| 参数 | OpenAI (GPT-4o/o3) | Claude (Anthropic) | Gemini (Google) | Mistral |
|---|---|---|---|---|
| `temperature` | ✅ 0.0-2.0 | ⚠️ 0.0-1.0，Opus 4.7+ 禁用；Sonnet 4.6 详见第13章 U3 | ✅ 0.0-2.0 | ✅ |
| `top_p` | ✅ | ⚠️ 与 temperature 互斥，Opus 4.7+ 禁用；Sonnet 4.6 详见第13章 U3 | ✅（字段名 `topP`） | ✅ |
| `top_k` | ❌ | ⚠️ 支持（旧模型）但 Opus 4.7+ 禁用；Sonnet 4.6 支持情况详见第13章 U3 | ✅（字段名 `topK`，最大 500） | ❌ |
| `frequency_penalty` | ✅ | ❌ | ❌ | ✅ |
| `presence_penalty` | ✅ | ❌ | ❌ | ✅ |
| `max_tokens` | ✅（字段名 `max_completion_tokens`） | ✅（**必填**，无默认值） | ✅（字段名 `maxOutputTokens`） | ✅ |
| `stop` / `stop_sequences` | `stop`（数组） | `stop_sequences`（数组） | 无直接等价 | `stop` |
| `stream` | ✅ SSE | ✅ SSE | ✅ SSE | ✅ |
| `seed` | ✅（确定性输出） | ❌ | ✅ | ✅ |
| `logit_bias` | ✅ | ❌ | ❌ | ❌ |
| `safe_prompt` | ❌ | ❌ | `safetySettings`（独立字段） | ✅（Mistral 特有） |
| `systemInstruction` | ❌ | ❌（用独立 `system` 字段） | ✅ | ❌ |
| Thinking 控制 | `reasoning_effort`（o 系列） | `thinking` + `output_config.effort` | `thinkingBudget` / `thinkingLevel` | ❌ |

### 避坑

- Claude Opus 4.7+ 发送 `temperature`/`top_p`/`top_k` 将直接返回 **400 错误**（不是忽略，是拒绝）。置信度：high `[文档·多源]`
- `top_p` 与 `temperature` 在 Sonnet 4.5 / Haiku 4.5 上互斥，只能二选一发送（ST v1.14.0 源码 `isLimitedSampling` 正则覆盖这两款，逻辑已验证）。置信度：high `[运行时源码]`
- **Sonnet 4.6 的 sampling 状态**：官方迁移文档明确 Sonnet 4.6 可用 temperature 或 top_p（二选一），但 ST v1.14.0 的 `isLimitedSampling` 正则不覆盖 `sonnet-4-6`，意味着该 ST 版本会无条件向 Sonnet 4.6 发送全部参数——是否导致 400 需真机验证，详见第13章 U3。置信度：medium·推导未验证 `[运行时源码 + 文档·单源]`

---

## 4 Claude (Anthropic) 专有参数与行为

### 4.1 请求体标准结构

**请求结构**　`system` 支持字符串或内容块数组。下例用数组给指定块标注缓存位置。Opus 4.8 的最后一条消息应为 `user`。

来源：Anthropic 官方 API 文档 + ST `chat-completions.js` 源码 ｜ 适用版本：Anthropic API 2026-06 ｜ 置信度：high `[运行时源码 + 文档·多源]`

```json
{
  "model": "claude-opus-4-8",
  "max_tokens": 4096,
  "system": [
    {
      "type": "text",
      "text": "你是一个角色扮演助手...",
      "cache_control": {"type": "ephemeral"}
    }
  ],
  "messages": [
    {"role": "user", "content": "你好，请简短介绍自己。"}
  ],
  "stop_sequences": ["Human:", "\n\nHuman:"],
  "stream": true
}
```

**注意事项**：
- 内容块级 `cache_control` 放在对应块中。末尾预填行为取决于模型，见第 8.2 节。
- `max_tokens` 是**必填字段**，无默认值，漏填直接报错。

---

### 4.2 Sampling 参数废弃时间线（重大坑）

**核心结论**：Anthropic 在 Opus 4.7 及以上型号彻底废弃 sampling 参数，发送非默认值即 400。

来源：Anthropic 迁移文档 + narracomm 报道 + ST GitHub issue #4929 ｜ 适用版本：Anthropic API 2026-Q2 ｜ 置信度：high `[文档·多源 + 社区]`

| 模型 | temperature | top_p | top_k | 处理方式 |
|---|---|---|---|---|
| Claude 3.x / Opus 4.5 及以前 | ✅ 0.0-1.0 | ✅ | ✅ | 正常发送 |
| Claude Sonnet 4.5 / Haiku 4.5 | ⚠️ | ⚠️ 与 temp 二选一 | ❌（top_k 单独无限制，但 isLimitedSampling 不删它） | 只能发 temp 或 top_p 其中一个 |
| Claude Sonnet 4.6 | ⚠️ temp 或 top_p 二选一 | ⚠️ 与 temp 二选一 | ❓（官方未明确，详见第13章 U3） | **置信度：medium·单源孤证 `[文档·单源]`**，需真机验证 |
| Claude Opus 4.7 / Opus 4.8 | ❌ | ❌ | ❌ | **发送即 400 错误** |
| Claude Fable 5 / Mythos 5 | ❌ | ❌ | ❌ | **发送即 400 错误** |

**版本差异**　1.14.0 的 `isLimitedSampling` 未覆盖 Sonnet 4.6、Opus 4.7 与 4.8。1.19.1 已按模型处理这些参数，先核对实际使用的版本、接入方式与请求字段，见第 9 节。

**Anthropic 官方替代控制方案**：
- 用 prompt engineering 控制风格（sampling 参数不再生效）
- 对推理深度使用 `output_config.effort`

---

### 4.3 Thinking / Adaptive Thinking 参数

**重要区分**：API 层面（Anthropic 官方）已迁移至 `adaptive` 模式；但 ST v1.14.0 服务端源码仍用旧 `budget_tokens` 格式。以下分两层说明。

来源：Anthropic Adaptive Thinking 文档（API 层）+ ST v1.14.0 `chat-completions.js` 源码（ST 行为层）｜ 适用版本：Anthropic API 2026-06 / ST v1.14.0 ｜

#### Anthropic API 官方现状（high `[文档·多源]`）

| 模型代 | 旧 API（状态） | 新 API |
|---|---|---|
| Opus 4.6 / Sonnet 4.6 | `thinking: {type:"enabled", budget_tokens: N}`（已弃用，仍可用） | `thinking: {type:"adaptive"}` 推荐 |
| Opus 4.7 / Opus 4.8 | `thinking: {type:"enabled", ...}` → **400 错误** | `thinking: {type:"adaptive"}` 唯一方式 |
| Fable 5 / Mythos 5 | 无法禁用 | always on，`{type:"disabled"}` 不支持 |

#### Effort 参数（控制思考深度，与 adaptive 配合使用）

```json
{
  "thinking": {"type": "adaptive", "display": "summarized"},
  "output_config": {"effort": "medium"}
}
```

| effort 值 | 行为 |
|---|---|
| `max` | 无约束深度思考，始终思考 |
| `xhigh` | 深度探索（仅 Fable 5 / Mythos 5 / Opus 4.8 / 4.7） |
| `high`（默认） | 几乎始终思考 |
| `medium` | 中等思考，简单问题可能跳过 |
| `low` | 最小化思考 |

#### ST v1.14.0 实际发送格式（medium·推导未验证 `[运行时源码]`）

**⚠️ 草稿原声明需要修正**：ST v1.14.0 源码（`chat-completions.js` 第256-259行）用的是旧 `budget_tokens` 格式：

```js
// ST v1.14.0 实际代码
requestBody.thinking = {
    type: 'enabled',
    budget_tokens: budgetTokens,
};
```

**ST v1.14.0 不发送** `reasoning_effort` 或 `include_reasoning` 至 Anthropic 端点（这些字段仅用于 OpenAI/OpenRouter 端点）。issue #5558 的 "ST 发 reasoning_effort 到 Claude" 报告适用于更高版本（若有此 issue），v1.14.0 源码中 Claude 路径未见此格式。建议在使用高版本 ST（1.15+）时自行抓包验证实际请求体。置信度：medium·推导未验证

**避坑**：若启用 thinking 且出现结构冲突（末尾 assistant prefill + thinking 块），ST 会触发 `fixThinkingPrefill` 逻辑将末尾 assistant 消息转为 user 消息，行为变化须注意。置信度：high `[运行时源码]`（v1.14.0 第267-269行可直读）

---

### 4.4 Prompt Caching 参数（ST 配置）

**核心结论**：ST 通过 `config.yaml` 控制 Anthropic Prompt Caching 行为，启用后对 `system` 数组末尾项追加 `cache_control`。

来源：ST 社区文档 + 源码 ｜ 适用版本：ST 1.14.x+ ｜ 置信度：high `[社区 + 运行时源码]`

ST `config.yaml` 相关键：
```yaml
claude:
  enableSystemPromptCache: true    # 系统提示启用 cache_control
  cachingAtDepth: 2                # 从倒数第 2 条消息开始缓存（偶数值，避免 0）
  enableChatHistoryCaching: true
```

当 `enableSystemPromptCache: true` 时，ST 对 `system` 数组最后一项追加 `"cache_control": {"type": "ephemeral"}`。

**避坑**：ST v1.14.0 源码（第141-145行）对 `cachingAtDepth` 的处理：若值为**负数或非整数**则禁用深度缓存（设为 -1）；**设为 0** 会触发 `cachingAtDepthForClaude` 对所有消息追加 cache_control（非"不缓存"，而是"全部缓存"）。避免设为 0 的原因是命中率极差而非无效。建议设为 2 或 4。置信度：high `[运行时源码]`

---

## 5 Google Gemini 专有参数与行为

### 5.1 请求体标准结构

**核心结论**：Gemini 的消息格式与 OpenAI 不同，角色名为 `user`/`model`，所有生成参数集中在 `generationConfig` 子对象内，系统提示走 `systemInstruction` 独立字段。

来源：ST v1.14.0 `chat-completions.js` `sendMakerSuiteRequest()` 函数（注：草稿原称 `sendGoogleRequest()`，v1.14.0 实际函数名为 `sendMakerSuiteRequest()`）｜ 适用版本：ST 1.14.x / Gemini API 2026-06 ｜ 置信度：high `[运行时源码]`（`thinkingBudget` 直读；`thinkingLevel` 为推断，详见第13章 U2）

```json
{
  "contents": [
    {"role": "user", "parts": [{"text": "你好"}]},
    {"role": "model", "parts": [{"text": "你好！"}]}
  ],
  "systemInstruction": {
    "parts": [{"text": "你是一个角色扮演助手"}]
  },
  "generationConfig": {
    "temperature": 1.5,
    "topP": 0.9,
    "topK": 500,
    "maxOutputTokens": 2048,
    "responseMimeType": "text/plain",
    "seed": 42,
    "thinkingConfig": {"thinkingBudget": 1024}
  }
}
```

### 5.2 关键差异速查

| 差异点 | Gemini 特有行为 |
|---|---|
| 角色名 | `user` / `model`（不是 `assistant`） |
| 生成参数位置 | 均在 `generationConfig` 子对象内（camelCase） |
| 系统提示 | `systemInstruction.parts[].text`（独立字段） |
| 安全设置 | 以当前提供商、接入方式和目标模型的实际策略为准 |
| 思考参数 | ST 1.19.1 根据预算函数返回的类型选择 `generationConfig.thinkingConfig` 内的字段，见第 9 节 |

**兼容提示**　上例演示接受整数预算的型号。换模型时先核实其支持的配置。保留提供商的安全设置，不把请求字段当作支持所有内容的保证。

**接口差异**　ST 1.14.0 的旧映射只作历史参考。第 9 节说明 1.19.1 如何转换 `generateContent` 参数。使用 Google [Interactions 接口的思考等级表](https://ai.google.dev/gemini-api/docs/thinking)时，按对应接口和型号选 `thinking_level`，先核对支持范围再写入请求。

---

## 6 OpenAI (GPT-4o / o 系列) 专有参数

### 核心结论

OpenAI Chat Completion 格式是 ST 其他 provider 对齐的"基准格式"。o 系列推理模型新增 `reasoning_effort` 参数，移除 `temperature`。

来源：OpenAI 官方文档 + ST 源码 ｜ 适用版本：ST 1.16.x / OpenAI API 2026-06 ｜ 置信度：high `[文档·多源]`

#### 标准 GPT-4o 请求

```json
{
  "model": "gpt-4o",
  "messages": [
    {"role": "system", "content": "你是助手"},
    {"role": "user", "content": "你好"},
    {"role": "assistant", "content": "你好！"}
  ],
  "temperature": 0.8,
  "top_p": 0.9,
  "frequency_penalty": 0.5,
  "presence_penalty": 0.3,
  "max_completion_tokens": 2048,
  "stop": ["Human:"],
  "seed": 42,
  "stream": true
}
```

#### o3 / o4-mini 推理模型请求

```json
{
  "model": "o3",
  "reasoning_effort": "high",
  "messages": [
    {"role": "user", "content": "..."}
  ],
  "max_completion_tokens": 4096
}
```

**避坑**：o 系列不接受 `temperature`；`max_tokens` 字段名已变更为 `max_completion_tokens`（旧字段 ST 可能仍发旧名，需验证）。

---

## 7 Prompt Post-Processing 五种模式

### 核心结论

ST Chat Completion 后端的 `postProcessPrompt()` 提供 5 种模式，控制消息数组在发送前如何整理格式。不同 provider 对消息格式有不同要求，选错模式会导致格式错误或内容丢失。

来源：ST API Connections 文档 + `prompt-converters.js` 源码 ｜ 适用版本：ST 1.14.x+ ｜ 置信度：high `[文档·多源 + 运行时源码]`

| 模式 | 行为 | 推荐场景 |
|---|---|---|
| **None** | 最小处理，消息按原样发送 | 所有 API 兼容时 |
| **Merge consecutive** | 合并连续同角色消息（同 role 相邻消息合为一条） | 通用推荐 |
| **Semi-strict** | 合并同角色 + 只允许一条 system 消息 | Claude / Gemini |
| **Strict** | 严格交替角色（user→assistant→user），用占位符填充 | 要求严格格式的 API |
| **Single user message** | 将全部历史压平为一条用户消息 | 极简场景 |

**重要**：Merge / Semi-strict / Strict 额外**移除 tool calls**（除非选 "with tools" 变体）。

### Claude 推荐配置组合

在 ST UI 中选择以下组合：

| 设置项 | 推荐值 |
|---|---|
| API Type | Chat Completion |
| Source | Claude (Anthropic) |
| Use system prompt | ✅（仅 Claude/Gemini 有效） |
| Squash system messages | ✅ |
| Prompt post-processing | Semi-strict 或 Strict |
| Assistant prefill | Claude 4.6 起留空。固定开头可写在用户要求或系统指令中 |
| Enable system prompt cache | ✅（config.yaml 中设置，cachingAtDepth: 2） |

---

## 8 System Prompt 与 Prefill 处理差异

### 8.1 System Prompt 合并策略

**核心结论**：各 provider 的 system prompt 传递路径不同，不可假定 system 消息处理一致。

来源：ST 文档 + 源码 ｜ 适用版本：ST 1.14.x+ ｜ 置信度：high `[文档·多源 + 运行时源码]`

| API 类型 | system prompt 处理 |
|---|---|
| **Claude** | `claude_use_sysprompt: true` → 所有 system 消息（到第一条 user/assistant 前）合并为 `system` 数组字段独立发送 |
| **Gemini** | 合并为 `systemInstruction` 字段 |
| **OpenAI** | system 消息保留在 `messages` 数组中（`role: "system"`），随其他消息一起发送 |
| **Mistral** | 类似 OpenAI，支持 `safe_prompt` 布尔值 |

**`squash_system_messages` 设置**（ST 全局选项）：将 messages 数组中多个连续 system 消息合并为单条，减少格式错误。

---

### 8.2 Prefill（assistant_prefill）机制

#### Claude（按模型版本判断）

根据 [Anthropic 消息说明](https://platform.claude.com/docs/en/build-with-claude/working-with-messages)，预填是把 `assistant` 文本放在消息列表的最后。仅 4.5 和更早且尚在服务的型号接受这种用法。4.6 及以后直接预填会导致请求失败。历史中的正常助手消息照常保留。

ST 1.19.1 的 Claude 路径在 `fixThinkingPrefill` 或 `noPrefillModel` 命中时，会把末尾的 `assistant` 转成 `user`。切换模型后核对最终角色顺序，避免把本应由助手说的话变成玩家输入。

#### OpenAI Chat Completion（不原生支持 prefill）

**结论**：OpenAI 不支持真正的 prefill，末尾 assistant 消息只是上下文历史，不是续写起点。

来源：ST GitHub issue #4429 + 社区实测 ｜ 置信度：medium·单源孤证 `[社区]`（单一 issue 来源，行为理解合理但无真机系统性验证，不符合 high 标准）

- ST 添加的末尾 assistant 消息会被 OpenAI 当作"已生成的上文"而非 prefill
- `add_generation_prompt: false` 方案已被 ST 标记为 not planned（issue #4429）
- 若只要固定前缀，把格式要求写入普通指令，并检查第一段实际输出。中转服务不能保证目标模型支持预填。

---

## 9 Claude 型号与请求适配

### 9.1 先确认服务状态（2026-12-15）

按提供商、模型完整 ID 和调用日期核对。[Anthropic 官方型号表](https://platform.claude.com/docs/en/models/overview)用于选型，[下线与迁移清单](https://platform.claude.com/docs/en/about-claude/model-deprecations)用于处理已有预设。以下只覆盖直连 Claude API 的代表性变化，第三方平台另查其目录。

| 预设中的模型 ID | 核验日的状态 | 处理 |
|---|---|---|
| `claude-opus-4-1-20250805` | 已于 2026-08-05 退役 | 停止用于新请求 |
| `claude-sonnet-4-5-20250929` | 已于 2026-11-30 退役 | 迁移时同时移除末尾预填 |
| `claude-opus-4-5-20251101` | 已弃用，计划于 2027-01-22 退役 | 迁移前再查官方日期 |
| `claude-opus-4-8`、`claude-sonnet-4-6` | 官方仍列在役 | 按具体型号复核采样与思考参数 |
| `claude-opus-5-5`、`claude-sonnet-5-5`、`claude-haiku-5-5`、`claude-fable-5-2` | 官方列在役 | 先确认账号可用性与客户端适配，再选用于具体任务 |

### 9.2 再看酒馆发了什么（ST 1.19.1）

- [Claude 直连路径](https://github.com/SillyTavern/SillyTavern/blob/82b64a45c34facbc98ff4b9f33c067d3ccab6a17/src/endpoints/backends/chat-completions.js#L251-L395)对匹配的 Opus 4.7、4.8、Fable 和 Opus 5、Sonnet 5 型号移除 `temperature`、`top_p`、`top_k`。Sonnet 4.6 命中受限采样分支，按 `top_p` 的值保留一种。实际 ID 带提供商前缀时要重新确认匹配结果。
- 支持思考且预算函数返回字符串时使用 `thinking.type = adaptive` 和 `output_config.effort`。传统整数预算分支仍存在。预设滑块的值不能直接说明最终发送的字段。
- [Google 请求转换](https://github.com/SillyTavern/SillyTavern/blob/82b64a45c34facbc98ff4b9f33c067d3ccab6a17/src/endpoints/backends/chat-completions.js#L603-L627)在支持思考配置的模型上，把整数预算映射到 `thinkingBudget`，把非空字符串映射到 `thinkingLevel`。换型号先查[在役情况](https://ai.google.dev/gemini-api/docs/deprecations)。
- 排障时仅保留版本、模型 ID、参数名称、类型和脱敏错误。不要复制密钥、原始聊天、请求头或整份日志。模型切换后重新估算同一份样本的词元数。以上为源码核对，未调用收费服务。

---

## 10 Anthropic Prompt Caching 完整配置

### 10.1 最小缓存 Token 门槛

**核心结论**：各模型的最小可缓存 token 数不同，低于门槛的内容无法写入缓存（不报错，直接不缓存）。

来源：Anthropic Prompt Caching 文档（2026-06-28 核实） ｜ 置信度：high `[文档·多源]`

| 模型 | 最小 token 数（Claude API） |
|---|---|
| Claude Fable 5 / Mythos 5 | 512（Bedrock 上为 1,024） |
| Claude Mythos Preview | 2,048 |
| Claude Opus 4.8 | 1,024 |
| Claude Opus 4.7 | 2,048 |
| Claude Opus 4.6 / 4.5 | 4,096 |
| Claude Sonnet 4.6 / 4.5 | 1,024 |
| Claude Haiku 4.5 | 4,096 |

### 10.2 计费倍率

| 类型 | 倍率（相对基础输入价） |
|---|---|
| 基础输入 | 1.0x |
| 5 分钟 cache write | 1.25x |
| 1 小时 cache write | 2.0x |
| cache read | **0.1x**（节省 90%） |

### 10.3 缓存失效场景

**避坑**：以下操作会使 Prompt Cache 失效：
- 在 `adaptive`、`enabled`、`disabled` 之间切换 thinking 模式：**消息缓存失效**；**system prompt 和 tools 缓存保留**（Anthropic 文档原文："System prompts and tools remain cached despite thinking parameter changes"）。置信度：high `[文档·多源]`
- 修改 system prompt 内容（任何字符变化）：system 缓存失效。置信度：high `[文档·多源]`
- 更改 `cachingAtDepth` 值：已缓存的消息深度位置改变，等效内容变化。置信度：medium·推导未验证 `[推断]`

---

## 11 高频避坑清单（TOP 10）

**置信度：各条目独立标注**

1. **采样参数被拒绝**　先区分直连和中转，再核对第 9 节的模型匹配。新版已删除部分不兼容参数，旧预设的额外字段仍需检查。

2. **思考配置不匹配**　先核实实际发送的是自适应强度还是整数预算。旧版行为仅对对应版本有效。

3. **Prefill 在 OpenAI Chat Completion 下无效**  
   若期望回复从指定内容开始，优先写在用户要求中，验证目标后端是否支持末尾预填。
   置信度：medium·单源孤证 `[社区]`（仅社区 issue 支撑，无真机实测数据；结论本身合理但支撑等级不足 high）

4. **Gemini 角色名是 `model` 不是 `assistant`**  
   ST 的 `convertGooglePrompt()` 负责转换，自行写代码时注意，直接发 `assistant` 会被 Gemini API 拒绝。  
   置信度：high `[运行时源码]`

5. **Gemini 设置差异**　先看直连、Vertex 或其他转发服务实际支持的字段及内容策略。

6. **Claude 系统指令**　简单内容可用字符串。需要指定缓存块时，按第 4 节使用内容块数组。

7. **squash_system_messages 在 OpenRouter + Claude 路由下不一定生效**  
   OpenRouter 可能将 system 消息独立传递，需结合 "Semi-strict" 后处理模式。  
   置信度：medium·推导未验证 `[社区]`  
   验证路径：用 OpenRouter 发请求 + 查看 OpenRouter dashboard 的实际 payload

8. **模型切换后的词元预算**　同一段内容在不同模型上的占用可能不同。用目标模型重新计数，保留输出余量。
   置信度：high `[文档·多源]`

9. **Prompt Caching 与 thinking 模式切换会破坏消息缓存**  
   在 `adaptive` 和 `enabled`/`disabled` 之间切换会使**消息缓存**失效；**system prompt 和 tools 缓存保留**。（原草稿描述正确，置信度标注不变。）  
   置信度：high `[文档·多源]`

10. **`claude_max_temp = 1.0`（ST 前端内置上限）**  
    ST 前端 `openai.js`（第139行）硬编码 `claude_max_temp = 1.0`，UI slider 上限受此约束；Claude API 本身上限也是 1.0（Sonnet 4.5 及以前）；Opus 4.7+ 已完全废弃 temperature，此上限对新模型无实际意义。  
    置信度：high `[运行时源码]`（v1.14.0 `public/scripts/openai.js` 第139行直读）

---

## 12 请求示例

先确认服务商、模型权限与费用。以下示例按接口分别说明，只做离线语法核对，未发送请求。

### 12.1 Claude Opus 4.8 直连（无 thinking，纯文本生成）

**注意**：不发 temperature/top_p/top_k，这些在 Opus 4.7+ 会 400。

```python
import anthropic

client = anthropic.Anthropic()

response = client.messages.create(
    model="claude-opus-4-8",
    max_tokens=4096,
    system=[
        {
            "type": "text",
            "text": "你是示例学园的AI助手。",
            "cache_control": {"type": "ephemeral"}
        }
    ],
    messages=[
        {"role": "user", "content": "请以「示例学园是」开头，介绍一下学院。"}
    ],
    stop_sequences=["Human:", "\n\nHuman:"],
    stream=False
)
for block in response.content:
    if block.type == "text":
        print(block.text)
```

### 12.2 Claude Opus 4.8 + Adaptive Thinking

```python
import anthropic

client = anthropic.Anthropic()

response = client.messages.create(
    model="claude-opus-4-8",
    max_tokens=16000,
    thinking={"type": "adaptive", "display": "summarized"},
    output_config={"effort": "medium"},
    messages=[{"role": "user", "content": "分析这段剧情的逻辑漏洞..."}]
)
for block in response.content:
    if block.type == "thinking":
        print("已返回思考摘要块")
    elif block.type == "text":
        print(f"回复：{block.text}")
```

### 12.3 Google GenAI SDK（Python）

[Google 的 SDK 说明](https://ai.google.dev/gemini-api/docs/libraries)已将旧版 `google-generativeai` 列为停止积极维护。新工程用 `google-genai`。示例假设运行环境已提供授权，`GEMINI_MODEL` 为项目自行配置的在役文本模型 ID。运行会向提供商发出请求，需先确认网络和费用许可。

```python
import os
from google import genai

client = genai.Client()
response = client.models.generate_content(
    model=os.environ["GEMINI_MODEL"],
    contents="请用一句话介绍雨后的校园。",
)
print(response.text)
```

### 12.4 直接构建 Gemini API 请求（手动格式）

```python
payload = {
    "contents": [
        {"role": "user", "parts": [{"text": "你好"}]},
        {"role": "model", "parts": [{"text": "你好！"}]},
        {"role": "user", "parts": [{"text": "继续..."}]}
    ],
    "systemInstruction": {
        "parts": [{"text": "你是一个角色扮演助手"}]
    },
    "generationConfig": {
        "temperature": 1.5,
        "topP": 0.9,
        "topK": 40,
        "maxOutputTokens": 2048
    }
}
# 注意：角色名用 "model" 不是 "assistant"
```

---

## 13 悬而未决：需真机验证的问题

> 本章记录当前置信度不足以据此施工的开放问题。验证前不得将这些条目的结论用于生产。

| 编号 | 悬案 | 不确定度 | 验证路径 |
|---|---|---|---|
| **U1** | 旧版和转发服务如何处理 Claude 思考参数 | medium | ST 1.19.1 直连见第 9 节。其余按版本与实际请求核对 |
| **U2** | 目标 Gemini 型号允许的等级及预算范围 | medium | 先查该型号文档，再对照第 9 节的两类字段 |
| **U3** | 旧宿主或转发服务是否保留互斥参数 | medium | 1.19.1 直连 Sonnet 4.6 已有筛选逻辑，核对转发后的字段 |
| **U4** | ST `squash_system_messages` 在 OpenRouter + Claude 路由下实际行为（OpenRouter 是否透传 system 数组） | medium | 用 OpenRouter 发请求 + 查看 OpenRouter dashboard 的实际 payload |
| **U5** | 前端预填改写后的角色顺序 | medium | 先移除不支持的预填，核对最终请求的末尾角色，见第 8.2 节 |
| **U6** | Anthropic `cachingAtDepth` 与 adaptive thinking 共存的缓存命中率（两种机制叠加效果） | medium | 观察 API 响应的 `usage.cache_read_input_tokens` 字段，统计多轮对话的缓存命中情况 |

### 矛盾点记录（两派并列，不强统一）

**矛盾 A：Claude system 字段——字符串 vs 数组**

- 派别 1（Anthropic 官方示例）：`system` 应为数组格式 `[{type, text, cache_control?}]`，支持 `cache_control`
- 派别 2（社区简化实践）：直接传字符串也被 API 接受，简化代码
- 现状：两者均可用，但字符串格式**不支持 Prompt Caching**；建议统一用数组格式

**矛盾 B：ST Prompt Post-Processing 与 Claude 的最优模式**

- 派别 1（ST 文档）：推荐 Semi-strict（合并同角色 + 限单条 system）
- 派别 2（社区 RP 实践）：Strict 模式减少格式错误，尤其长对话时
- 现状：两者都能工作，差异在于对 tool calls 和长对话的处理；建议短对话 Semi-strict，长 RP 叙事 Strict

---

## 参考来源

| 来源 | 类型 | 可信度 |
|---|---|---|
| [ST API Connections 文档](https://docs.sillytavern.app/usage/api-connections/) | 文档·官方 | high |
| [ST Chat Completions 文档](https://docs.sillytavern.app/usage/api-connections/openai/) | 文档·官方 | high |
| [ST Reasoning 文档](https://docs.sillytavern.app/usage/prompts/reasoning/) | 文档·官方 | high |
| [ST Advanced Formatting 文档](https://docs.sillytavern.app/usage/core-concepts/advancedformatting/) | 文档·官方 | high |
| [ST GitHub chat-completions.js (staging)](https://github.com/SillyTavern/SillyTavern/blob/staging/src/endpoints/backends/chat-completions.js) | 运行时源码 | high |
| [ST DeepWiki AI Integration](https://deepwiki.com/SillyTavern/SillyTavern/3-ai-integration) | 文档·多源 | high |
| [Anthropic Models Overview](https://platform.claude.com/docs/en/about-claude/models/overview) | 文档·官方 | high |
| [Anthropic Adaptive Thinking](https://platform.claude.com/docs/en/build-with-claude/adaptive-thinking) | 文档·官方 | high |
| [Anthropic Prompt Caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching) | 文档·官方 | high |
| [ST Issue #4929 - temperature/top_p 互斥](https://github.com/SillyTavern/SillyTavern/issues/4929) | 社区 | medium（单一 issue，结论需与源码交叉印证） |
| [ST Issue #5558 - Claude Opus 4.7 reasoning 参数错误](https://github.com/SillyTavern/SillyTavern/issues/5558) | 社区 | medium（ST 版本未确认；v1.14.0 源码不能印证此 issue 描述的行为） |
| [Narracomm: Anthropic 废弃 sampling 参数](https://www.narracomm.com/anthropic-deprecates-temperature-top_p-and-top_k-on-newer-opus-models/) | 文档·单源 | medium（单源，需与 Anthropic 官方迁移文档交叉印证后方为 high） |
| [ST 1.16.0 release notes](https://github.com/SillyTavern/SillyTavern/discussions/5155) | 文档·官方 | high |
| [ST 1.15.0 release notes](https://github.com/SillyTavern/SillyTavern/discussions/4926) | 文档·官方 | high |
