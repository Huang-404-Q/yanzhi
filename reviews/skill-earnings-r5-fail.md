# 财报解读第五轮确认 · 失败路径

**未通过，0 P0 / 6 P1。** 通过条件为整轮 0 P0 且 0 P1。本轮逐项复核 R4 的 7 项 P1，对照当前 skill、命令、README、网关和测试。网关 59 项测试在禁用网络后通过，失败场景用模拟回包和临时 SQLite 复现。聊天输出风险依据 skill 和命令判断，宿主回答未实测。 [R4 失败路径](skill-earnings-r4-fail.md)

### P1-1 · Tushare 指标仍有两套报告期键（R4 P1-1）

指标表和利润表同时返回 `end_date=2025-09-30` 时，实测 `periods=["20250930"]`、`as_of=20250930`，营收也已使用 `20250930`，EPS 和口径未确认的 ROE 仍用 `2025-09-30`。按 `as_of` 查找指标会把已有 EPS 判为缺失，同期同比也会丢失操作数。指标表各字段应使用归一化后的 `_period`。 [Tushare 指标期键](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L195) · [利润表期键](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L222) · [skill 期间规则](../skills/earnings-review/SKILL.md#L17)

### P1-2 · 最新期全空的主源仍压住可用次源（R4 P1-2）

东财 Q3 所有指标为 `None`、Q1 有营收，Tushare Q3 有 EPS 和营收。实测首调仍返回东财 Q3，`degraded=false`，再次调用直接命中同一空 Q3。东财只检查是否有任意期间存在数据，选源随后接受第一个身份已验证的回包。skill 虽要求标注「最新期无可用指标」，三行结论门槛仍允许在最新期全空时进入。取数时应尝试有最新期数据的次源，输出时应将最新期可用值纳入结论门槛。 [东财有效值检查](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L212) · [选源](../gateway/yanzhi_gateway/adapters/multi.py#L121) · [skill 缺值与结论](../skills/earnings-review/SKILL.md#L65)

### P1-3 · 升级后仍无法回退到合格的旧版 Tushare 快照（R4 P1-3）

在 `v2` 键写入身份已验证、标准季末且有指标值的 Tushare 快照，分别用旧全码 `600519.SH` 和裸码 `600519`。实时源故障时，两种快照在 TTL 内和年龄约 21601 秒时都返回 `SOURCE_ERROR`。同样的裸码快照写在 `v3` 键下实测可返回 `stale`。当前只查 `v3` 键，升级期间会失去健康旧快照。回退前需对旧快照重新校验证券、报告期、指标和年龄。 [缓存版本与键](../gateway/yanzhi_gateway/server.py#L52) · [过期回退](../gateway/yanzhi_gateway/server.py#L106) · [版本键测试](../gateway/tests/test_round1_fixes.py#L389)

### P1-4 · 解析异常仍可中断回退，缺财报的清单仍能通过（R4 P1-4）

模拟新浪返回重复行索引的 DataFrame，解析抛出 `ValueError`。实测新浪作次源会使正常东财结果变成 `SOURCE_ERROR`。东财故障时，同一异常也会跳过可用 Tushare 和符合年龄上限的东财快照。改用字典回包时，`.empty` 抛出 `AttributeError`，财报调用未写入清单。同一 `run_id` 先查两次行情、一次资料后复现，清单返回 `consistent=true`、`complete=true`、`tool_calls=3`、`failures=0`。现有 skill 按数量判定，财报失败分支只检查结构化错误或空指标表，工具抛错、清单调用失败也没有明确的兜底。应把上游解析失败纳入适配器故障转移，并要求清单含本轮同证券、`periods=8` 的成功财报条目，才展示复现摘要。 [新浪解析](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L165) · [选源和次源核对](../gateway/yanzhi_gateway/adapters/multi.py#L121) · [回退边界](../gateway/yanzhi_gateway/server.py#L112) · [清单状态](../gateway/yanzhi_gateway/provenance.py#L199) · [skill 流程](../skills/earnings-review/SKILL.md#L58) · [命令](../commands/earnings.md#L15)

### P1-5 · 新浪参考缓存仍压住已恢复的东财（R4 P1-5）

冷缓存下令东财失败，新浪回包以 `identity_verified=false` 写入财报缓存。恢复东财并确认同一请求已可正常取数后，网关仍返回 `source=sina`、`cache_state=hit`。当前读缓存早于选源，参考回包按正常六小时 TTL 写入，期间的请求仍无法给出具名解读。未验证身份的财报回包应在重新尝试已验证来源后才作为参考返回。 [热缓存与写入](../gateway/yanzhi_gateway/server.py#L99) · [财报 TTL](../gateway/yanzhi_gateway/server.py#L50) · [身份门槛](../skills/earnings-review/SKILL.md#L37)

### P1-6 · 命令仍把错市场代码列为可用示例（R4 P1-6 的命令与 skill 残余）

`/earnings` 列出的 `600519.SZ` 和 `600519.BJ` 实测均返回 `SYMBOL_ERROR`，照抄会令财报解读失败。合法输入 `SH600519` 的三个成功工具回包均使用裸码 `600519`，skill 对「与请求一致」未规定先按同一证券解析规则比较，按原字符串核对会误停。命令应使用市场匹配的示例，skill 应明确保留并验证用户显式交易所，再比较规范化证券身份。 [命令示例](../commands/earnings.md#L8) · [证券解析](../gateway/yanzhi_gateway/utils.py#L33) · [skill 身份规则](../skills/earnings-review/SKILL.md#L37)
