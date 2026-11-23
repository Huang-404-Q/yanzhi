# 持仓复盘最终确认（#2）｜静态审查，P0 0，P1 4，P2 1
- **P1｜北证 50 指数可按股票取价。** `get_quote("899050.BJ")` 通过北交所号段校验。合成腾讯回包头 `v_bj899050`、内部代码 `899050`、47 个字段及正价格，网关返回成功行情。见 [代码校验](../gateway/yanzhi_gateway/utils.py#L62) · [腾讯解析](../gateway/yanzhi_gateway/adapters/tencent_adapter.py#L59)。
- **P1｜东财行情把未经校验的交易所标为已验证。** 请求 `600519.SH`，合成东财表仅含代码 `600519` 和价格 `12`，网关仍返回 `identity_verified=true`，该价格可作为沪市持仓的计算输入。见 [东财筛选](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L41) · [默认身份](../gateway/yanzhi_gateway/adapters/base.py#L24)。
- **P1｜持仓模板遗漏价格冲突警示。** 同一证券、同一时点的盘中两源报价分别为 12 和 10，网关返回 `conflict`。照模板用主源为 100 股计算市值 1,200 元时，模板缺少次源、时点、冲突值和容差的披露。见 [行情交叉校验](../gateway/yanzhi_gateway/adapters/multi.py#L66) · [持仓模板](../skills/portfolio-review/SKILL.md#L36)。
- **P1｜同一轮的多标的清单无法逐只校验。** 用同一 `run_id` 为 `600519.SH` 和 `000001.SZ` 取价，再分别带 `symbol` 取清单，两次均返回 `consistent=false` 和整轮摘要，无法提供模板所列的各标的摘要。见 [执行流程](../skills/portfolio-review/SKILL.md#L31) · [清单校验](../gateway/yanzhi_gateway/server.py#L719)。
- **P2｜跨交易所汇总措辞。** 「不同市场」是否包含沪、深、北三家 A 股交易所，规则未明示。见 [汇总规则](../skills/portfolio-review/SKILL.md#L25)。
