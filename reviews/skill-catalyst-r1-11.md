# 事件雷达 R1 静态审查

- **P1 交易所标识丢失**。输入 `/catalysts 000001.SH`，命令按六位代码提取 `000001`，网关将其解析为 `000001.SZ` 并查询深市个股。传入完整的 `000001.SH` 时，网关会拒绝市场标识冲突。[命令](../commands/catalysts.md#L8) · [证券解析](../gateway/yanzhi_gateway/utils.py#L62)
- **P1 无代码公告被标为身份已核验**。查询 `600519` 时，合成两条有日期和标题的公告，代码分别为 `"600519"` 和 `None`，后者标题为「平安银行关于股份回购的公告」。`dropna()` 使整批通过校验，网关返回两条并标记 `identity_verified=true`。[公告适配器](../gateway/yanzhi_gateway/adapters/announcement_adapter.py#L38) · [身份默认值](../gateway/yanzhi_gateway/adapters/base.py#L24) · [网关](../gateway/yanzhi_gateway/server.py#L182)
- **P1 解禁公告漏计**。仅有一条标题为「关于限售股份上市流通的提示性公告」的公告时，标题命中零个关键词，按规则进入「未分类」，「事件」计数为 0，漏掉已披露的解禁事项。[分类规则](../skills/catalyst-radar/SKILL.md#L14) · [分类统计](../skills/catalyst-radar/SKILL.md#L41)
