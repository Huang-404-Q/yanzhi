# earnings-review 失败路径审查

**0 P0，5 P1。** 依据本地提示词与代码，并用模拟上游回包和内存缓存调用实际网关函数。输出风险依据 skill 规则判断，离线探针验证的是工具回包与清单状态。

## P1 · 异常报告期可成为最新期，缺季度时存在错减风险

东财把任何合法公历日当作有效报告期。离线输入 `20250331`、`20250930`、`20251130`，网关排序后返回 `as_of=20251130`、`degraded=false`。skill 模板直接使用「最新期」。即使剔除异常日期，`20250930` 的上一条仍是 `20250331`。硬规则写了「同年上一期」，常见错误一节才单独指出 Q3 要减 H1。若按列表相邻行取值，就会把 Q2 和 Q3 的合计标成 Q3。

先验证日期为标准季末且 `as_of` 与最新有效期一致，再按期键逐指标查找紧邻季末和上年同日。Q3 缺 `YYYY0630` 时写「无法推导」。用仓库 fixture 的四期数据作对照，首期是 `20250930` 且无 `20240930`，现有硬规则明确要求写「无法计算同比」，有 H1 的流量项仍可推单季。[skill 硬规则与常见错误](../skills/earnings-review/SKILL.md#L12) · [东财报告期处理](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L158)

## P1 · 全空财报作为成功回包缓存，遮住可用次源

东财返回正确代码和有效报告期但缺少所有指标列时，每个指标值都会变成 `None`。即使次源身份已验证且有数值，路由仍保留全空主源。离线复现得到 `degraded=false`、`cross_check.status=no_overlap`，下一次调用命中全空缓存，清单仍为 `complete=true`。skill 只规定逐项填缺失，模板仍要求给出收入和利润方向，缺少「本期无可用财务指标」的退出条件。

将全空回包视为财报源不可用，继续尝试已验证次源，并避免写入正常缓存。当前报告期无可用指标时，直接说明覆盖为空并省略财务结论与派生值。将 `no_overlap` 明示为「无可比数据」。[东财指标映射](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L175) · [财报源选择](../gateway/yanzhi_gateway/adapters/multi.py#L127) · [缓存写入](../gateway/yanzhi_gateway/server.py#L105) · [交叉校验状态](../gateway/yanzhi_gateway/crosscheck.py#L299) · [输出模板](../skills/earnings-review/SKILL.md#L38)

## P1 · 身份未验证的财报仍可进入具名解读

已验证源故障时，网关可以回退到新浪，返回 `provenance.fields.identity_verified=false`、`degraded=true` 和交叉校验 `unavailable`，财报仍放在普通的 `data` 中。离线回放确认该状态。skill 要求首行披露降级，但随后仍要求以公司名和代码给出同比、单季和盈利结论。若行情或公司资料成功，标题可使用已知公司身份，正文却可能把无法归属的财务数字写成该公司的业绩。

直接检查财报自身的 `identity_verified`。为 `false` 或缺少验证证据时，输出财报身份待核实和来源信息，省略具名财务结论及推导。已验证身份的降级回包仍可按实际可用字段解读，并注明财报来源和降级原因。[新浪回退](../gateway/yanzhi_gateway/adapters/multi.py#L127) · [身份及降级字段](../gateway/yanzhi_gateway/server.py#L101) · [首行规则和模板](../skills/earnings-review/SKILL.md#L16)

## P1 · Tushare 缓存校验导致财报无法回退到过期缓存

Tushare 把传入的完整代码写进 `data.symbol`，如 `600519.SH`。网关写入回包后，用裸码 `600519` 检查热缓存及过期缓存。离线回放同一请求时，热缓存被跳过。缓存年龄为 `21601` 秒且上游失败时，Tushare 返回 `SOURCE_ERROR`，同样条件下东财走 `cache_state=stale` 并显著标记降级。两者都在财报允许回退的缓存年龄范围内。

统一财报缓存的证券标识，按包含交易所的规范代码核对。过期回退时，在财报结论前披露报告期与缓存年龄，对超过回退上限的请求输出不可用原因。[Tushare 财报标识](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L241) · [缓存期限及证券匹配](../gateway/yanzhi_gateway/server.py#L28) · [过期回退](../gateway/yanzhi_gateway/server.py#L76) · [skill 缓存披露](../skills/earnings-review/SKILL.md#L74)

## P1 · 工具异常绕过回退和清单，财报失败仍可能显示运行完整

东财回包缺 `REPORT_DATE` 会抛出 `KeyError`。离线回放证实，主源抛错会跳过可用次源和过期缓存，次源在交叉校验时抛错也会让已经取到的主源财报丢失。该异常越过 `get_financials` 的结构化错误处理，清单没有财报失败条目。同次运行若仅行情成功，仍可得到 `failures=0`、`complete=true`。skill 直接取摘要并套用财报模板，缺少对工具异常、财报条目缺失和 manifest 调用失败的处理。

在适配器边界把回包结构错误转成 `AdapterError`，让主源故障触发回退、次源故障仅影响校验。skill 同时处理结构化 `error` 和工具调用失败，财报缺失时明确写「本次未能获取财报」及可用的失败原因，省略分析。引用摘要前核对本轮 `run_id` 和财报条目。清单不可得时明确披露。[东财字段读取](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L158) · [主源和次源异常处理](../gateway/yanzhi_gateway/adapters/multi.py#L127) · [工具错误记录和捕获](../gateway/yanzhi_gateway/server.py#L157) · [清单完整性判断](../gateway/yanzhi_gateway/provenance.py#L191) · [skill 流程](../skills/earnings-review/SKILL.md#L23)
