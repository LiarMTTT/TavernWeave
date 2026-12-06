# 整卡世界观设计

## 目录

1. 职责范围与创作决策
2. 确定可玩规模（小型 / 中型 / 大型）
3. 仅构建游玩所需的设定
4. 事实、认知与知情程度
5. 结构化正文与作者规则
6. 按选定规模推进创作
7. 串联世界、状态、条目与开场
8. 完备性核对

## 1. 职责范围与创作决策

本指南用于构建整张角色卡的可玩世界，并将其与角色、开场白和状态系统对齐，适用于 `text`、`mvu_zod` 与 `hybrid` 卡。单本世界书的条目切分、加载机制与正文改写由 [worldbook-design-and-writing](../../worldbook-design-and-writing/SKILL.md) 负责（旧版[独立作者规则](#51-standalone-author-rules)入口保留在下文）。

新建角色卡将世界与人物设定放入绑定世界书，六个传统提示词字段默认留空；维护旧卡时保留仍在生效的字段用法。已确认设定、提议、待定项与已否决方案统一记入[创作依据](creative-authority.md)（需要时可借[世界书设计工作表](../assets/templates/worldbook-design.md)辅助梳理），不把示范文本里的地名或类型套路带入作者项目。

## 2. 确定可玩规模（小型 / 中型 / 大型）

新建或重构世界时按[世界书范围与规模](../../worldbook-design-and-writing/references/planning-and-loading.md#1-scope-size-and-authority)确认 **小型 / 中型 / 大型**，后续局部修改直接沿用既定规模。

## 3. 仅构建游玩所需的设定

围绕目标体验按需核查以下要素，无需逐项填满：
- **空间跨度**：故事发生的时间与可到达地点，哪些远方背景刻意留白；
- **因果与资源**：关键现象的触发/终止条件、稀缺资源或委托经费的获取代价、规则执行方；
- **动线连通**：地点之间的往返关系、耗时及单向或限时限制；
- **信息与行动**：各角色的知情来源、玩家可选行动及适用例外。

不为凑齐百科目录而凭空扩写力量等级表、编年史或大陆版图；仅就一两项真正改变玩法的分歧请作者拍板。涉及具体行动代价、路线移动与可选事件结算时，衔接[世界因果、玩法与可选事件](world-mechanics-and-scenarios.md)。

## 4. 事实、认知与知情程度

按[分离客观事实与角色知情边界](../../worldbook-design-and-writing/references/writing-contracts.md#4-facts-knowledge-and-degrees-of-awareness)写明客观真相与在场各人的知情差异；仅当知情变化需要跨回合驱动后续分支时，才交由[变量系统](variable-systems.md)维护。

## 5. 结构化正文与作者规则

专名界定、模态力度、同条例外与改稿守恒标准遵循[世界书正文写作规范](../../worldbook-design-and-writing/references/writing-contracts.md)。

<a id="51-standalone-author-rules"></a>

### 5.1 独立作者规则

收到单条角色卡规则起草请求时，按[独立的作者规则](../../worldbook-design-and-writing/references/writing-contracts.md#standalone-author-rules)直接交付干净正文，不拉长成整卡问卷。

## 6. 按选定规模推进创作

遵循[规划世界书范围与加载机制](../../worldbook-design-and-writing/references/planning-and-loading.md#1-scope-size-and-authority)，在同一份整卡内容结构图上协同维护世界条目、角色档案、开场与状态字段。

## 7. 串联世界、状态、条目与开场

沿以下链路做一致性核对：

```text
已确认的世界事实与可玩范围
-> 确需跨轮记录的可变状态（按需引入）
-> 变量结构定义与更新/保持条件
-> 条目激活方式或显式读取条件
-> 接收模型与实际组装请求
-> 开场处境与初始状态一致
```

例如“旧校舍二楼连廊在晚自习铃响后落锁”是一条世界规则；当前时刻与玩家是否持有留校批条属于动态状态；值班风纪委员看错日期与批条本身是否有效是两件独立的事；若门禁开关可直接由当前时刻推算，就不必再额外增设一个由模型手写的门禁布尔字段以免前后失步。

## 8. 完备性核对

确认可玩场所具备支撑互动的具体细节、各开场分支与初始状态一致，且条目正文与 `manifest.json` 按[成对配置与分层验证](../../worldbook-design-and-writing/references/planning-and-loading.md#7-pair-validate-and-deliver-the-changed-scope)对齐后，再进入整卡[验证](validation.md)。
