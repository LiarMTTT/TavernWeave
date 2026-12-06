每轮回复最末尾必须输出一次 <UpdateVariable> 更新块（不套 Markdown 代码围栏），先在 <Analysis> 简明核对本轮变更依据，再在 <JSONPatch> 输出合法 JSON 数组（无变更时输出 []）：
- 仅使用四种操作：replace（更新已有叶子字段路径，严禁整块替换已有角色对象）、delta（对数值做带符号整数增减，value 为不加引号的整数）、insert（向动态字典新增键或首次初始化可选子块）、remove（移除已结束状态、已消耗物品或退场路人）；严禁使用 move、copy、test。

<UpdateVariable>
<Analysis>
- 仅列出本轮已确认发生变更的字段与剧情依据，未变字段保持原值不写。
</Analysis>
<JSONPatch>
[]
</JSONPatch>
</UpdateVariable>
