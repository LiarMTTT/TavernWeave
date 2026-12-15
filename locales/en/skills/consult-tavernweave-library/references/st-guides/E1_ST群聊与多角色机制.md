# ST Group Chat and Multi-Character Mechanics

> Document version: v1.0.0 ｜ Last updated: 2026-07-14

> A complete reference to SillyTavern Group Chat mechanics, covering speaker selection, character card injection, layered lorebooks, STscript controls, and practical patterns.

---

## Confidence Levels

- **high**: Cross-checked against multiple official sources or confirmed by analysis of runtime source code known to have been merged. Safe to implement directly.
- **medium**: Based on a single documentation source, an inference from source code, a community discussion, or an unresolved historical bug. May be used as a reference, but critical paths must be verified in a live instance.
- **low**: An isolated claim with no traceable source. Do not implement based on it.

Evidence types: `[运行时源码]` / `[真机]` / `[文档·多源]` / `[文档·单源]` / `[社区]` / `[推断]`

Collection date: 2026-06-28  
Source verification based on: SillyTavern v1.14.0 + mature local cards (Card A 2.5.0 / Card B 2.6.0)

---

## Table of Contents

1. Mechanics Overview
2. Member Management
3. Speaker Selection Strategies
   - 3.1 Strategy Overview
   - 3.2 Natural Order's Three-Step Algorithm
4. Character Info Handling Modes
   - 4.1 Swap Character Cards (Default)
   - 4.2 Join Character Cards (Merge Mode)
   - 4.3 Custom Separators with Join Prefix/Suffix
5. Key API Reference
   - 5.1 Group Chat Macros
   - 5.2 Core STscript Commands
   - 5.3 Key Source-Code Functions
6. Auto-mode
7. Differences Between Group and One-on-One Chats
   - 7.1 World Info / Lorebook
   - 7.2 Author's Note
   - 7.3 STscript Variables
   - 7.4 Regular Expressions (Regex Extension)
   - 7.5 Persona (User Persona)
   - 7.6 Regenerate
   - 7.7 Scenario Override
8. Practical Code Patterns
9. Common Pitfalls
10. Open Questions (Live Verification Required)
11. Sources

---

## 1. Mechanics Overview

SillyTavern Group Chat extends standard one-on-one chat so that multiple characters can participate in the same conversation.

**Core features:**

- **Shared chat history**: All members share one message stream. Members have no private context.
- **One active character per generation**: The speaker selection strategy determines who speaks in each generation. The generation type is always `Normal` (the same standard inference flow as clicking Send).
- **Character Info handling depends on the mode**: By default, each generation injects only the current speaker's card information (Swap mode). Join mode combines information from all members.
- **Major breaking change in 1.15.0 (2025-12)**: Group chat metadata now uses the same format as regular chats. Older group chat files migrate automatically, and the migrated files are incompatible with older versions.

Sources: docs.sillytavern.app/usage/core-concepts/groupchats, DeepWiki, ST Discussion #4926  
Applicable versions: v1.14.0+ (see the breaking change in 1.15.0)  
Confidence: **high** `[文档·多源]`

---

## 2. Member Management

| Action | Description |
|------|------|
| Add a member | Any existing character card can join. New members are inserted at the top of the list by default. |
| Reorder members | Use the up and down arrows in the list to change the order. |
| Mute | Disables automatic speaking for that member. Force Talk can still make them speak. |
| Force Talk | Makes the specified member speak, bypassing all activation strategies. |
| Remove a member | Removes the member from the group and leaves the character card intact. |
| Peek Definitions | Quickly preview or edit a member's character card without leaving the group chat. |

Source: docs.sillytavern.app/usage/core-concepts/groupchats  
Applicable versions: v1.12.0+  
Confidence: **high** `[文档·多源]`

---

## 3. Speaker Selection Strategies

### 3.1 Strategy Overview

| Strategy | How it works | Use case |
|------|------|---------|
| **Manual** | The user selects a speaker from the menu or uses the `/trigger <名字>` command. | Full manual control |
| **Natural Order** | Three steps: @mention → Talkativeness → random fallback. | Simulating natural conversation |
| **List Order** | Cycles through the member list from top to bottom. | Taking turns in a fixed order |
| **Pooled Order** | Prefers a random member who has not spoken since the latest user message. After everyone has spoken, selects from members other than the last speaker. | Rotating speakers (see Section 9) |

Source: docs.sillytavern.app/usage/core-concepts/groupchats  
Applicable versions: v1.12.0+  
Confidence: **high** `[文档·多源]`

### 3.2 Natural Order's Three-Step Algorithm

**Step 1 — @Mention Detection**

- Extract group member names from the last message.
- **Whole-word matches only**: For a character named "Misaka Mikoto", both "Misaka" and "Mikoto" trigger a match. "Misa" does not.
- Add members whose names are mentioned to the list of activation candidates.
- **Characters do not respond to mentions of themselves in their own messages unless "Allow Self Responses" is enabled.**

**Step 2 — Probabilistic Activation by Talkativeness**

- For each member who was not mentioned, independently determine whether they speak using their Talkativeness value.
- The probability scales linearly from 0% to 100%.
  - 0% = completely shy (responds only to mentions)
  - 100% = always speaks
  - Default: 50%
- Configure this in the character card's Advanced Definitions panel.

**Step 3 — Random Fallback**

- If neither Step 1 nor Step 2 activates anyone, randomly choose one member with talkativeness > 0. If every member's talkativeness is 0, randomly choose from all members.
- Natural Order excludes the previous speaker (`bannedUser`) during mention matching and Talkativeness selection unless "Allow Self Responses" is enabled. If nobody activates and all eligible members have zero Talkativeness, however, the random fallback draws from all members and may select the previous speaker again. Do not treat consecutive-turn prevention as an absolute guarantee.

Sources: docs.sillytavern.app/usage/core-concepts/groupchats + v1.14.0 source code; checked 2026-12-15 against fixed ST 1.19.1 commit `82b64a45`, `public/scripts/group-chats.js:1143-1200`
Applicable versions: v1.12.0+  
Confidence: **high** `[文档·多源]` (the fixed ST 1.19.1 runtime source `[运行时源码]` confirms the `bannedUser` scope and fallback exception; live group-chat behavior was not tested)

---

## 4. Character Info Handling Modes

This setting controls how character card information (description / personality / scenario / example messages / character note) is injected for each generation in a group chat.

### 4.1 Swap Character Cards (Default)

**Key findings:**

- Each generation injects only the current speaker's complete character card.
- Other members' cards are completely omitted from the context.
- The Character Note is injected as usual.

Source: docs.sillytavern.app/usage/core-concepts/groupchats  
Applicable versions: v1.12.0+  
Confidence: **high** `[文档·多源]`

### 4.2 Join Character Cards (Merge Mode)

**Key findings:**

- Combines the character cards of all enabled members into one joint prompt, following the member list order.
- Fields listed for merging: description, personality, scenario, example messages, character note.
- Sub-options (corresponding to `group_generation_mode` in the source code):
  - `Include muted` (`APPEND` mode): Includes all members in the merge, including muted or disabled members.
  - `Exclude muted` (`APPEND_DISABLED` mode): Skips disabled or muted members, **but always includes the active speaker, even if marked as disabled** (source condition: `characterId !== index`).
- **Official documentation warning**: This mode can cause characters' personalities to blur or their traits to blend. It is not recommended for scenes that depend on distinct character personalities.

**Source-code analysis (v1.14.0) and bug update:**

Direct inspection of `getGroupCharacterCards()` confirms that the function **does not handle character_note at all**. Its return structure contains only `{description, personality, scenario, mesExamples}`. It remains unclear whether Join mode inserts character_note into the prompt through another context injection path, such as the Author's Note mechanism. That path has yet to be fully traced (see open question U1 in Section 10).

Issue #3550 (2025-02-24, status: Open/Not Reproducible): The original reporter described a missing character note, which is consistent with the source behavior. The "Not Reproducible" label may reflect differences in the version or configuration the maintainer tested. The character_note injection path in v1.14.0 still needs verification in a live instance.

Sources: docs.sillytavern.app + v1.14.0 source code (direct inspection of `getGroupCharacterCards()`) + Issue #3550  
Applicable versions: v1.12.0+ (bug reported in v1.12.12)  
Confidence: **high** `[运行时源码]` (direct inspection confirms which fields Join mode merges and confirms that character_note is excluded from the merge. U1 concerns only the possibility of another injection path for character_note.)

### 4.3 Custom Separators with Join Prefix/Suffix

In Join mode, you can customize the separator format for each character card field:

```
支持宏：
  {{char}}      替换为当前成员名
  <FIELDNAME>   替换为字段名（如 description、personality）

示例格式："## {{char}}'s <FIELDNAME>:"
```

> [!NOTE] Source-code detail (v1.14.0 `getGroupCharacterCards()`): Both the prefix and suffix are processed by `customBaseChatReplace()`. The replacement of `<FIELDNAME>` happens before the macro engine runs. The fields actually concatenated are description / personality / scenario / mesExamples (`mes_example`). **character_note (Character Note) is excluded** from the Join merge (see open bug question U1 in Section 4.2).

Sources: docs.sillytavern.app/usage/core-concepts/groupchats + v1.14.0 source code `getGroupCharacterCards()`  
Confidence: **medium · single source** `[文档·单源]` (there is only one documentation source. The function name and macro handling were cross-checked against `[运行时源码]`, but the entry as a whole is based on that single documentation source.)

---

## 5. Key API Reference

### 5.1 Group Chat Macros

| Macro | Meaning | Group chat behavior |
|----|------|---------|
| `{{char}}` | Current character name | Returns the current speaker's name |
| `{{user}}` | User/Persona name | Works as usual |
| `{{group}}` | List of group member names | Comma-separated, including muted members |
| `{{groupNotMuted}}` | List of unmuted members | Comma-separated, excluding muted members |
| `{{charIfNotGroup}}` | Character name in a one-on-one chat | Returns an empty string in group chats |
| `{{notChar}}` | All participants except the current speaker | Works in group chats |

Source: docs.sillytavern.app/usage/core-concepts/macros  
Applicable versions: v1.12.0+  
Confidence: **medium · single source** `[文档·单源]` (the list comes from a single official macro documentation page. The descriptions were checked against the original wording, but the specific group chat behavior of these macros has not been verified in source code or a live instance.)

### 5.2 Core STscript Commands

| Command | Syntax | Function |
|------|------|------|
| `/trigger` | `/trigger [角色名/1-based索引]` | Manually triggers the specified member to speak (Normal generation) |
| `/trigger` (empty) | `/trigger` | Randomly selects an unmuted member when given no input |
| `/sendas` | `/sendas 角色名 消息内容` | Sends a message as the specified character (no generation) |

Note: `/trigger` accepts a full name or a 1-based numeric index in the member list (for example, `/trigger 2` triggers the second member in the list).

Source: docs.sillytavern.app/usage/st-script  
Applicable versions: v1.12.0+  
Confidence: **high** `[文档·多源]`

### 5.3 Key Source-Code Functions (group-chats.js)

| Function | Purpose |
|------|------|
| `getGroupCharacterCards()` | Merges all members' character cards (Join/APPEND mode) and returns `{description, personality, scenario, mesExamples}`, **which excludes character_note** |
| `getGroupDepthPrompts()` | Aggregates all members' depth prompts (APPEND / APPEND_DISABLED modes). SWAP mode returns `[]` immediately |
| `regenerateGroup()` | Deletes all messages in the same batch by `gen_id` (this does not rewind to the last user message), then calls `generateGroupWrapper(false, 'normal', ...)` to trigger generation again |
| `validateGroup(group)` | Ensures members exist (matching by avatar or name) and removes duplicates |
| `setAutoModeWorker()` | Initializes the Auto-mode timer. The interval is configurable (`auto_mode_delay`, defaults to 5 seconds, constant `DEFAULT_AUTO_MODE_DELAY = 5`) |
| `_save(group, reload)` | Persists group metadata to `/api/groups/edit` |

> [!CAUTION] DeepWiki lists the function name `getGroupCharacterCardsLazy`, which **does not exist** in the v1.14.0 source code. The actual name is `getGroupCharacterCards()`. DeepWiki is AI-generated documentation. Function names may drift, so do not use it as a high-confidence source-code reference.

Source: v1.14.0 runtime source code (direct inspection of `public/scripts/group-chats.js`)  
Applicable version: v1.14.0  
Confidence: **high** `[运行时源码]` (the source code was read directly for this entry, and the DeepWiki citation was dropped)

---

## 6. Auto-mode

**Key findings:**

- When enabled, Auto-mode triggers generation automatically according to the selected speaker strategy, without requiring a click.
- **Trigger interval: 5 seconds after the previous message is sent** (implemented by `setAutoModeWorker()`).
- When the user starts typing in the input box, Auto-mode is disabled, but any queued generation does not stop immediately.
- Suitable for: unattended story progression and automatic dialogue demos.

Pitfall: Typing in the input box turns off Auto-mode. Any generation already queued continues while the user types, which can lead to an unexpected reply.

Sources: docs.sillytavern.app/usage/core-concepts/groupchats + v1.14.0 source code (`DEFAULT_AUTO_MODE_DELAY = 5`, `setInterval(groupChatAutoModeWorker, autoModeDelay * 1000)`)  
Applicable versions: v1.12.0+  
Confidence: **medium · single source** `[文档·单源]` (the 5-second interval was cross-checked against `[运行时源码]` in the source code. The claims that typing disables Auto-mode and that queued generation continues come from a single documentation source and were not directly verified in the source code.)

---

## 7. Differences Between Group and One-on-One Chats

### 7.1 World Info / Lorebook

| Level | Group chat behavior |
|------|---------|
| **Global World Info** | Applies to all chats, including group chats |
| **Chat-bound Lorebook** | Applies only to the chat it is bound to |
| **Character-bound Lorebook** | Each member's bound lorebook is activated. Entries are merged and sorted by Insertion Order as if they came from one large file |
| **Persona-bound Lorebook** | Layers follow this priority: Chat Lore > Persona Lore > Character/Global Lore |

**Key details:**

- During `getWorldInfoPrompt()`, the system gathers entries from Character World Info and auxiliary sources, merges them, and sorts them together by Insertion Order, with Character World Info entries taking precedence over Global WI.
- **"Include Names" toggle**: To use member names as WI trigger keywords in group chat (for example, to have the speaker prefix "Alice: hello" trigger an Alice-specific entry), you must enable this option. Otherwise, the prefix is not scanned.

**Conflicting evidence / open question:**

- Are all members' Character-bound Lorebooks scanned continuously, or only the active speaker's? The documentation does not specify. DeepWiki implies that all are loaded under APPEND logic, but Swap mode behavior requires verification in a live instance (see open question U2 in Section 10).

Sources: docs.sillytavern.app/usage/core-concepts/worldinfo, DeepWiki WI System  
Applicable versions: v1.12.0+  
Confidence: **medium · unverified inference** `[文档·多源 + 推断]` (basic WI behavior is supported by the official documentation and DeepWiki. The scope of continuous Character-bound Lorebook scanning remains an unverified inference. See U2.)

### 7.2 Author's Note

**Key findings:**

- **Global Author's Note** (set by the user in the chat interface): The configured injection frequency and position work as usual.
- **Character Note (the Character's Note field in the character card)**:
  - Swap mode: The active speaker's Character Note is injected as usual.
  - Join mode: The note may be missing (Issue #3550, live verification required).

**Historical bugs:**

- Issue #456 (closed): Author's Note was forced to `use_authors_note: false` once a group chat exceeded 2 messages. The issue is presumed fixed, but Issue #3030 (2024-10, status unclear) still reports that AN fails to inject in some group chat scenarios. Verification in a live instance is recommended.
- Verification method: In a group chat with 2+ messages, set AN frequency to 1. Intercept the API request in DevTools and inspect the value of the `use_authors_note` field.

Sources: docs.sillytavern.app, Issue #456, Issue #3030, Issue #3550  
Applicable versions: v1.12.0+ (bugs known in the v1.12.x series)  
Confidence: **medium · unverified inference** `[文档·单源 + 社区 Issue]` (multiple issues document the history, but the main bug, #456, is closed and #3030 has an unclear status. Actual AN behavior in v1.14.0 has not been verified in a live instance.)

### 7.3 STscript Variables

| Variable type | Scope | Group chat behavior |
|---------|--------|---------|
| Local (`/getvar`, `{{getvar::}}`) | Current chat metadata | Shared across the whole group chat, with no separate scope per member |
| Global (`/getglobalvar`, `{{getglobalvar::}}`) | Application-wide settings.json | Shared across group and one-on-one chats |
| Scoped (`/let`, `{{var::}}`) | Inside the closure block | Same behavior, with no group-chat-specific rules |
| Priority | local > global (when names match) | Same behavior in group chats |

**Key finding:**

The official documentation does not describe any differences in variable scope between group and one-on-one chats. The inference is that the variable system treats a group chat like any other chat. Local variables apply to the entire group's chat metadata, regardless of who is speaking.

Practical advice: To maintain separate variables for each character, use a naming convention with prefixes such as `alice_hp` and `bob_hp`, or use a namespace for global variables.

Source: docs.sillytavern.app/usage/st-script  
Applicable versions: v1.12.0+  
Confidence: **medium · unverified inference** `[文档·单源 + 推断]` (the documentation does not describe group chat variable scope. Sharing local variables across the entire group chat's metadata is a logical inference that has not been verified in a live instance.)

### 7.4 Regular Expressions (Regex Extension)

| Regex type | Group chat behavior |
|---------|---------|
| **Global scripts** | Stored in settings.json and apply to all characters and chats |
| **Scoped scripts (character-card-specific)** | Stored in the character card's extension data and apply only when that character is the active speaker |
| Processing order (v1.14.0) | GLOBAL → PRESET → SCOPED (Object.values insertion order) |

**Execution order confirmed in source code (v1.14.0):**

In `engine.js`, `SCRIPT_TYPES = { GLOBAL: 0, PRESET: 2, SCOPED: 1 }` has the explicit comment "ORDER MATTERS: defines the regex script priority". `getRegexScripts()` is flattened according to `Object.values(SCRIPT_TYPES).flatMap(type => getScriptsByType(type))`, giving the insertion order GLOBAL → PRESET → SCOPED, consistent with the documentation.

**Practical implications:**

Embedding a separate scoped regex in each character card lets each character trigger its own status bar updates or variable writes when it speaks, without interfering with other characters. A regex that must run every turn, such as a shared status update, belongs in global regex and must not be placed in a character-specific scoped regex.

Sources: docs.sillytavern.app/extensions/regex + v1.14.0 source code (direct inspection of `public/scripts/extensions/regex/engine.js`)  
Applicable versions: v1.14.0+ (Preset ordering change)  
Confidence: **high** `[运行时源码]` (confirmed by direct inspection of the source code, with documentation as supporting evidence only)

### 7.5 Persona (User Persona)

**Key findings:**

- The user has one active Persona in a group chat, visible to all members.
- The Persona description is injected into the context according to its Position setting in both group and one-on-one chats.
- A lorebook bound to the Persona takes effect at the Persona Lore level.
- **There is no per-member Persona mechanism.** This is a known design limitation.

Source: docs.sillytavern.app/usage/core-concepts/groupchats  
Applicable versions: v1.12.0+  
Confidence: **medium · unverified inference** `[文档·单源 + 推断]` (the lack of a separate Persona for each member is a known design limitation mentioned in the documentation. The details of Persona injection are inferred and have not been verified in a live instance.)

### 7.6 Regenerate

**Key findings:**

- **Standard Regenerate is unavailable in group chat** (standard shortcuts such as Ctrl+Alt+R behave differently).
- Replacement mechanism (exact source-code behavior): `regenerateGroup()` reads the last message's `gen_id`, then **deletes all messages in the same batch with a matching `gen_id`, in reverse order** (newer path), or stops when it encounters `is_user / is_system` (legacy fallback). After deletion, it calls `generateGroupWrapper(false, 'normal', ...)` to requeue generation.
- In group chat, the behavior is “delete the batch and requeue”. In one-on-one chat, it is “directly replace the last message”.
- The draft's original description, “delete all replies back to the last user/system message”, is inaccurate when gen_id is present. Only the matching batch is deleted. If the batch contains a single message, the effect is the same. If multiple characters spoke in the batch, all messages in that batch are deleted.

Sources: docs.sillytavern.app/usage/core-concepts/groupchats + v1.14.0 source code `regenerateGroup()` (direct inspection)  
Applicable versions: v1.14.0+  
Confidence: **high** `[运行时源码]` (direct inspection establishes the behavior more precisely than the documentation. The original documentation now serves as supporting evidence.)

### 7.7 Scenario Override

**Key findings:**

- Group-chat-only feature: Set one shared Scenario text that overrides the individual scenario fields in the character cards.
- This feature is unavailable in one-on-one chats.
- Source-code detail (`getGroupCharacterCards()`): In Join mode, Scenario Override is stored in `chat_metadata['scenario']`. If it is nonempty, it replaces the merged scenario result for all members (`baseChatReplace(scenarioOverride?.trim(), name1, name2) || scenarios.join('\n')`). In Swap mode, the main context assembly function handles the override using the same mechanism.

Sources: docs.sillytavern.app/usage/core-concepts/groupchats + v1.14.0 source code `getGroupCharacterCards()` (direct inspection)  
Applicable versions: v1.12.0+  
Confidence: **medium · single source** `[文档·单源]` (there is only one documentation source. Inspection of the relevant source logic `[运行时源码]` confirms Join mode behavior, but the Swap mode override path was not verified by direct inspection.)

---

## 8. Practical Code Patterns

### Pattern 1: Let an LLM Choose the Next Speaker

```stscript
/gen length=20 as=system "当前群聊成员：{{groupNotMuted}}。根据对话历史，谁最应该在此刻发言？仅返回一个角色的名字，不要其他内容。" | /trigger {{pipe}}
```

Use an LLM to decide who should speak based on the context, then pipe the result into `/trigger`.

Source: ST Discussion #4130 (experiment by PyroDevil, with guidance from maintainer Cohee1207)  
Confidence: **medium · single source** `[社区]` (based on one community discussion. Maintainer participation increases confidence, but there is no corroboration from documentation or source code. The pipe syntax and whether `/trigger` accepts piped output require verification in a live instance.)

### Pattern 2: Manually Trigger a Specific Member

```stscript
/trigger Alice
/trigger 2
```

Use either the character's full name or a 1-based list index (the second member in the list in this example).

Source: docs.sillytavern.app/usage/st-script  
Confidence: **high** `[文档·多源]`

### Pattern 3: Send with /sendas (No Generation)

```stscript
/sendas Alice 这是 Alice 直接说的一句话，不经过模型推理
```

Directly inserts a message as the specified character without triggering LLM generation.

Source: docs.sillytavern.app/usage/st-script  
Confidence: **high** `[文档·多源]`

### Pattern 4: Branch Conditionally Between Group and One-on-One Chat

```stscript
/if left="{{charIfNotGroup}}" rule=neq right=""
  /then "单聊逻辑：当前角色为 {{char}}"
  /else "群聊逻辑：成员包括 {{groupNotMuted}}"
```

`{{charIfNotGroup}}` returns an empty string in group chats, so it can be used to distinguish the two chat types and run different logic in each.

Source: docs.sillytavern.app/usage/core-concepts/macros  
Confidence: **medium · single source** `[文档·单源]` (the behavior of `{{charIfNotGroup}}` is described on the same official macro documentation page used for the macro list in Section 5.1. The STscript reference corroborates the syntax for `/if`. The combined logic is inferred.)

### Pattern 5: Use Scoped Regex for Independent Character State Updates

In Character A's card Regex:

```
模式：(\[A的状态变量:\s*)([^]]+)(\])
替换：<针对角色A的状态更新逻辑>
触发时机：仅当角色 A 为 active speaker 时执行
```

In Character B's card Regex:

```
模式：(\[B的状态变量:\s*)([^]]+)(\])
替换：<针对角色B的状态更新逻辑>
触发时机：仅当角色 B 为 active speaker 时执行
```

The two sets of scoped regex are fully independent and do not interfere with each other. This suits group chats in which each character maintains its own status bar.

Sources: docs.sillytavern.app/extensions/regex + v1.14.0 source code (execution order confirmed by direct inspection of engine.js)  
Confidence: **high** `[运行时源码]` (the source-code path `getScriptsByType(SCRIPT_TYPES.SCOPED)` confirms that scoped regex triggers only for the active speaker. This has also been verified in production with mature cards.)

### Pattern 6: Trigger the Equivalent of Force Talk

```stscript
/trigger 角色名
```

This is equivalent to the "Force Talk" button in the UI. It bypasses all activation strategies and forces the specified character to speak.

Source: docs.sillytavern.app/usage/st-script  
Confidence: **high** `[文档·多源]`

### Pattern 7: Use World Info Include Names with Group Chat Replies

Add a character name such as "Alice" to the keywords for a World Info entry and enable "Include Names" in the global WI settings. The "Alice" in a message's speaker prefix, such as "Alice: 你好", will be scanned as a trigger keyword.

Source: docs.sillytavern.app/usage/core-concepts/worldinfo  
Confidence: **medium · unverified inference** `[文档·单源 + 推断]` (the documentation describes how "Include Names" affects speaker prefix scanning. The prefix format and scan timing require verification in a live instance.)

---

## 9. Common Pitfalls

**1. Natural Order @Mentions Match Whole Words Only**

If the character name contains spaces, make sure the trigger word is one of the complete words in the name ("Misaka" or "Mikoto"). Abbreviations and nicknames such as "Misa" do not trigger a match.

**2. Join Mode Excludes Character Note from the Merge (Confirmed in Source Code)**

Direct inspection of the v1.14.0 source code `getGroupCharacterCards()` shows that the function's return structure contains only `{description, personality, scenario, mesExamples}` and that it **does not handle character_note at all**. This is by design, not a bug. Whether Join mode includes character_note in the prompt through a different path, such as the Author's Note injection layer, still requires verification in a live instance (U1). If you rely on Character Note to inject critical prompt content, prefer Swap mode or add the critical content to the description field as a fallback.

**3. Historical Author's Note Bug in Group Chat**

Older versions could forcibly disable AN. Although Issue #456 is closed, verifying that AN is injected correctly in a live instance is recommended. Use DevTools to inspect the value of the `use_authors_note` field in the API request.

**4. Join Mode Warning: Personalities May Blend**

The official documentation explicitly warns that Join mode can blur character personalities. It is not recommended for scenes that depend on distinct character personalities.

**5. Local Variables Apply to the Entire Group Chat**

Local variables in group chat do not distinguish between speakers. To maintain separate variables for each character, use a naming convention with prefixes such as `alice_hp` and `bob_hp`, or use a namespace for global variables.

**6. Scoped Regex Triggers Only for the Active Speaker**

Do not put a regex that must run every turn, such as a shared status update, in a character-specific scoped regex. Put it in global regex.

**7. Typing Turns Off Auto-mode**

As soon as the user types in the input box, Auto-mode turns off. Queued generation continues and can produce an unexpected reply.

**8. 1.15.0 Breaking Change to Group Chat Metadata**

Upgraded group chat files are incompatible with older versions. Verify which ST version your target users run before releasing a card that relies on group chat features.

**9. Regenerate Is Unavailable in Group Chat**

Group chat “regeneration” actually runs `regenerateGroup()`, which deletes all replies and requeues generation. In a one-on-one chat, regeneration directly replaces the last message.

**10. World Info Include Names Must Be Enabled**

To use member names as WI trigger keywords in group chat (for example, to have the speaker prefix "Alice: hello" trigger an Alice-specific entry), you must enable Include Names. Otherwise, the prefix is not scanned.

**11. Pooled Order's Reset Boundary (Source-Code Correction)**

Pooled Order **does not** explicitly reset the speaker pool once all members have spoken in a round. The actual behavior (`activatePooledOrder()` source code) is to scan backward from the latest message, **build a list of members who have spoken since the last user message** (`spokenSinceUser`), and randomly pick one of the members who have yet to speak (`haveNotSpoken`). If every member has already spoken (`haveNotSpoken` is empty), it picks randomly again from a pool that excludes the last speaker. This amounts to an implicit reset. There is no explicit reset. The reset boundary is therefore **each user message**. Completing a round in which all members speak does not define that boundary.

---

## 10. Open Questions (Live Verification Required)

| ID | Open question | Details | Verification method |
|------|------|---------|---------|
| **U1** | **Is Character Note merged in Join mode?** | Direct inspection of the source code (`getGroupCharacterCards()`) confirms that the function **does not merge character_note**. Its return value contains only description/personality/scenario/mesExamples. Whether Join mode injects character_note through another path, such as the Author's Note layer, has yet to be fully traced. | Open a group chat in Join mode, intercept the API request in DevTools, and check whether the character note appears in the prompt and where it is injected. |
| **U2** | **Are all members' Character-bound Lorebooks continuously scanned in Swap mode?** | The documentation only says that group chats are included. It does not specify whether only the active speaker's lorebook is scanned. | Bind a lorebook with different keywords to each of two characters. Use only a keyword for Character B and check whether B's lorebook entry is injected when Character A speaks. |
| **U3** | **Current Author's Note behavior in group chat** | Issue #456 is closed, but Issue #3030 (2024-10) still reports that AN is not injected. Its status is unclear. | In a group chat with 2+ messages, set AN frequency to 1 and inspect the value of `use_authors_note` in the API request. |
| **U4** | **Talkativeness distribution with Auto-mode + Natural Order** | Are the probabilities truly independent each turn, or are they weighted based on chat history? The source code shows independent random draws, but the interruption behavior when the user types still needs verification. | Give 3 characters different talkativeness values, run Auto-mode for 100 turns, and check whether the distribution of speaking turns matches independent probabilities. |
| **U5** | **/trigger behavior under non-Manual strategies** | Under List or Natural Order, does /trigger override the current strategy or add another speaking turn? | Switch to Natural Order, send `/trigger 角色名`, and observe whether it bypasses the current strategy's queue. |

---

## 11. Sources

- [Group Chats \| docs.sillytavern.app](https://docs.sillytavern.app/usage/core-concepts/groupchats/) — Official documentation page (primary reference)
- [SillyTavern-Docs/groupchats.md on GitHub](https://github.com/SillyTavern/SillyTavern-Docs/blob/main/Usage/Characters/groupchats.md) — Documentation source
- [DeepWiki — Group Chats](https://deepwiki.com/SillyTavern/SillyTavern/9-group-chats-and-multi-character-interactions) — Runtime source-code analysis
- [DeepWiki — World Info System](https://deepwiki.com/SillyTavern/SillyTavern/6.1-world-info-system) — World Info source-code analysis
- [Macros \| docs.sillytavern.app](https://docs.sillytavern.app/usage/core-concepts/macros/) — Complete macro list
- [STscript Reference \| docs.sillytavern.app](https://docs.sillytavern.app/usage/st-script/) — Scripting language reference
- [Regex Extension \| docs.sillytavern.app](https://docs.sillytavern.app/extensions/regex/) — Regex extension documentation
- [World Info \| docs.sillytavern.app](https://docs.sillytavern.app/usage/core-concepts/worldinfo/) — Complete World Info documentation
- [Issue #3550 — Character Notes not joined in group chat](https://github.com/SillyTavern/SillyTavern/issues/3550) — Bug report (status: Open/Not Reproducible)
- [Issue #456 — Author's Note disabled in group chat](https://github.com/SillyTavern/SillyTavern/issues/456) — Bug report (closed)
- [Discussion #4130 — LLM decide next speaker](https://github.com/SillyTavern/SillyTavern/discussions/4130) — Practical pattern from the community
- [Discussion #4795 — 1.14.0 changelog](https://github.com/SillyTavern/SillyTavern/discussions/4795) — Change to Preset/Scoped regex ordering
- [Discussion #4926 — 1.15.0 changelog](https://github.com/SillyTavern/SillyTavern/discussions/4926) — Breaking change to the metadata format
- [Chinese Documentation Mirror — groupchats](https://docs.eigeen.cc/usage/core-concepts/groupchats/) — Chinese-language reference
