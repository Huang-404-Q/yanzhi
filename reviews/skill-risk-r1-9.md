# 风险扫描 R1 静态审查

- **P1｜新浪单源回退被表述为有身份佐证。** 让东财失败、新浪返回至少 3 条有效日线且无可用缓存，工具返回 `history_identity_verified=false`、`history_cross_check.status=unavailable`，适配器的降级说明仍声称数值一致性保证身份，Skill 也要求转述为有数值佐证。见 `gateway/yanzhi_gateway/adapters/history_adapter.py:38–75`、`gateway/yanzhi_gateway/server.py:601–606`、`skills/risk-scan/SKILL.md:16–17`。
- **P1｜东财请求代码被当成回包身份。** 请求 `600519.SH`，令东财响应的 `data.code` 为 `000858` 且带至少 3 条有效 K 线，新浪不可用且缓存为空。本地 AKShare 用请求参数填充「股票代码」列，适配器因此核验通过，风险指标被归给 `600519`。见 `.venv/Lib/site-packages/akshare/stock/quote/stock_hist_em.py:989–1008`、`gateway/yanzhi_gateway/adapters/history_adapter.py:57–75,86–98`、`gateway/yanzhi_gateway/server.py:601–605`。
- **P1｜缺失日线使 20 日收益错位。** 令连续 251 个交易日 D1 至 D251 的回包缺 D240，D230、D231、D251 收盘依次为 100、110、121。工具仍计 250 条，按行倒数得到 `121/100−1=21%`，按交易日应为 `121/110−1=10%`，同时把 D239 至 D241 的两日收益计作单日。见 `gateway/yanzhi_gateway/adapters/history_adapter.py:99–113`、`gateway/yanzhi_gateway/server.py:582–610`、`skills/risk-scan/SKILL.md:39–40`。
- **P1｜最大回撤披露公式使用全窗口最高价。** 250 个收盘价从 100 单调上涨至 125，按模板和回包公式 `min(收盘/期间最高−1)` 得 −20%，实现以截至当日的滚动峰值为分母，返回 0%。见 `skills/risk-scan/SKILL.md:39`、`gateway/yanzhi_gateway/server.py:591–595,614–617`。
