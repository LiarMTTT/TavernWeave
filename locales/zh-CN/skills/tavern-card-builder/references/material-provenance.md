# 素材到世界书条目的来源追溯

长篇原作小说、设定笔记、历史聊天或外部调研材料只是候选证据，不会自动等同于本卡最终采用的设定。引用外部或大体量资料制卡时，按四级链路保持可追溯。

## 四级追溯链

```text
原始素材片段 -> 提炼出的设定主张 -> 目标世界书条目/组件 -> 审阅与验收记录
```

每一级使用稳定 ID。一条世界书条目可汇总多条主张，一条主张也可引用多处原文片段；浓缩改写时保留支撑它的源片段编号，便于日后核查而无需重翻整部原著。

## 素材登记格式

```json
{
  "id": "MAT-001",
  "title": "素材标题",
  "sourceType": "user-file",
  "locator": "repo-relative/path-or-user-visible-label",
  "contentHash": "sha256:...",
  "license": "private-user-material",
  "privacy": "project-private",
  "authority": "reference",
  "notes": "该材料能证明什么、不能证明什么"
}
```

严禁在公开交付文档中写入本机私有绝对路径、凭据、带签名的临时链接、完整私人聊天导出或内部隐私标识；私有材料只记项目相对路径或稳定标签加哈希摘要。

## 主张记录格式

```json
{
  "id": "CLM-001",
  "statement": "单条可独立核对的设定陈述",
  "state": "proposed",
  "sourceFragments": ["MAT-001#L10-L18"],
  "confidence": "high",
  "conflicts": [],
  "targetEntries": ["ENT-001"]
}
```

合法状态仅限 `extracted`（已摘录）、`proposed`（提议采用）、`confirmed`（作者已确认）、`rejected`（已否决）、`superseded`（已被新决定替代）。摘录出原文不代表自动采用，只有作者明确拍板后才进入 `confirmed`。

## 目标条目映射格式

```json
{
  "id": "ENT-001",
  "kind": "worldbook",
  "title": "稳定条目标题",
  "claimIds": ["CLM-001"],
  "status": "planned",
  "recipient": "plot-model",
  "sourcePath": "worldbook/02_世界/entry.md",
  "acceptanceIds": ["ACC-001"]
}
```

将素材摘录、二创取舍、条目成文与独立审校分步完成。两份来源说法冲突时并列保留并记录作者最终裁决，不要擅自揉成一个两边都不靠的折中设定。

## 落笔前六项核查

1. 每条关键设定是否都标明了支撑它的源片段或作者明确决定？
2. 单条主张是否拆得足够干净，否决其中一点时不会误伤其他有效事实？
3. 目标条目是否有明确的唯一接收模型或运行时归属？
4. 为衔接剧情而合理推演的过渡内容，是否已如实标为推演而非原著明文？
5. 日后局部重修该条目时，能否直接按记录定位依据而不用重读整套原始资料库？
6. 原作保真、前后矛盾、漏项、隐私脱敏与提示词体积是否已分别核验？
