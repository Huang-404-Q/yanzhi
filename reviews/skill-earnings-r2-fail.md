# 财报解读失败路径二轮确认

**0 个 P0，5 个仍有实际影响的 P1。首轮 0 FIXED、3 PARTIAL、2 STILL。**

复核了首轮五项、当前 skill、`/earnings`、README 和 `stock-snapshot` 的 description。命令沿用 skill，两个 description 将同比和单季解读指向 `earnings-review`。离线用模拟上游回包和内存缓存调用实际网关函数，确认下列回包与清单状态。对聊天输出的判断依据当前规则和模板。 [首轮评审](skill-earnings-r1-fail.md) · [命令](../commands/earnings.md#L10) · [README](../README.md#L19) · [速览 description](../skills/stock-snapshot/SKILL.md#L3)

## P1-1 · PARTIAL · 非季末仍可成为最新报告期

固定期间映射已经修复相邻期错减。Q3 缺同年 `0630` 时须写「无法推导」。离线送入 `20250331`、`20250930`、`20251130`，东财仍返回 `as_of=20251130`、`degraded=false`。模板直接展示「最新期」，可能把 11 月末的数值当成最新财报。先筛选标准季末，再核对 `as_of` 与最新有效期。没有有效期时退出财报解读。 [东财日期筛选](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L158) · [日期校验](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L210) · [单季规则](../skills/earnings-review/SKILL.md#L13) · [报告期模板](../skills/earnings-review/SKILL.md#L47)

## P1-2 · STILL · 全空主源被缓存并遮住可用次源

东财回包有合法代码和报告期，全部指标为 `None`。Tushare 同期有营收，网关仍返回东财、`degraded=false`、`cross_check.status=no_overlap`。再次请求命中全空缓存，清单仍为 `complete=true`。现有缺值规则适用于单项计算，模板仍进入「三行结论」。全空回包应触发尝试其他已验证源，并跳过正常缓存。本期全空时说明覆盖为空，省略财务结论和派生值，将 `no_overlap` 写成「无可比数据」。 [指标映射](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L175) · [选源](../gateway/yanzhi_gateway/adapters/multi.py#L127) · [缓存写入](../gateway/yanzhi_gateway/server.py#L120) · [交叉校验](../gateway/yanzhi_gateway/crosscheck.py#L306) · [三行结论](../skills/earnings-review/SKILL.md#L51)

## P1-3 · PARTIAL · 身份未验证的财报仍可进入具名解读

skill 与命令新增身份核对，skill 要求显著提示。离线让已验证财报源失败、公司资料成功，新浪仍返回带请求代码和两期 EPS 的普通 `data`，同时置 `provenance.fields.identity_verified=false`、`degraded=true`。现行规则允许「仅作参考」，后续仍套用具名模板，可能把无法验证归属的 EPS 写成该公司同比。应以财报自身的身份标记作准入条件。标记为 `false` 或缺失时，只报告来源和身份待核实，省略具名财务数字、推导与结论。 [新浪返回字段](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L222) · [回退](../gateway/yanzhi_gateway/adapters/multi.py#L140) · [身份规则](../skills/earnings-review/SKILL.md#L23) · [具名模板](../skills/earnings-review/SKILL.md#L45)

## P1-4 · STILL · Tushare 财报无法命中热缓存或过期缓存

网关按规范代码写入缓存键，校验载荷时却拿裸码和 Tushare 的 `data.symbol=600519.SH` 比较。离线重复请求仍为 `miss`。在缓存年龄 `21601` 秒且上游失败时，Tushare 返回 `SOURCE_ERROR`，同条件下东财能返回 `stale`。新增过期秒数提示只有拿到 `stale` 回包才会触发。统一按含交易所的规范代码校验财报缓存，回退时在结论前写明报告期和缓存年龄。 [Tushare 代码](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L241) · [缓存校验及回退](../gateway/yanzhi_gateway/server.py#L46) · [过期提示](../skills/earnings-review/SKILL.md#L26)

## P1-5 · PARTIAL · 异常可跳过财报回退及失败记录

skill 已规定 `get_run_manifest` 读取失败写「未获取」。东财缺 `REPORT_DATE` 仍抛 `KeyError`。离线验证主源抛错会跳过可用次源及允许回退的过期缓存，次源抛错也会中断已取得的主源结果。同一 `run_id` 下仅行情成功时，manifest 仍返回 `failures=0`、`complete=true`，没有 `get_financials` 条目。当前流程直接取摘要并套用模板，可能把仅含行情的摘要当作财报证据。适配器应将回包结构错误转换为 `AdapterError`。skill 和命令应在财报结构化报错、调用异常或缺失时明确输出失败原因并省略分析，引用摘要前核对 reset 返回的 `run_id` 和对应财报条目。 [日期列读取](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L159) · [主次源异常处理](../gateway/yanzhi_gateway/adapters/multi.py#L127) · [工具异常处理](../gateway/yanzhi_gateway/server.py#L205) · [清单完整性](../gateway/yanzhi_gateway/provenance.py#L195) · [skill 流程](../skills/earnings-review/SKILL.md#L33) · [命令流程](../commands/earnings.md#L12)
