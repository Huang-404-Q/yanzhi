# 研值 YanZhi 工程复核 · 第四轮

## 1. 是否还有 P0

**有。第三轮受污染的东财财报缓存可在升级后继续归到请求证券名下。** 第三轮和当前实现均使用 `v1` 缓存键。当前热读与过期回退只检查结果载荷，缓存中的 `data.symbol` 又是从请求填充的，无法证明原财报行的身份。用第三轮记录中的身份检查逻辑和同一个 SQLite 文件复现了该问题。请求 `600519.SH`，上游返回有身份的 2026 年中报 EPS 1 和缺身份的三季报 EPS 123。旧逻辑写入三季报后，当前网关热读仍返回 EPS 123。把缓存推进到 TTL 之后并令上游失败，`stale` 回退再次返回 EPS 123。财报缓存从写入起最多可用于 30 天内的过期回退。 [第三轮复现](round3-eng.md) · [第三轮缓存版本记录](round3-eng.log#L670) · [当前缓存键](../gateway/yanzhi_gateway/server.py#L28) · [热读与过期回退](../gateway/yanzhi_gateway/server.py#L46) · [东财结果使用请求代码](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L189)

## 2. 五项修复是否成立

| 项目 | 结论与证据 |
| --- | --- |
| 东财财报剔除空身份行 | **对第三轮的空值反例成立。** 使用空缓存重放相同报文，首次响应和随后的热命中都只返回中报 EPS 1。全空身份报错；若混入空字符串，整批报错。旧缓存的升级问题见上。 [东财身份过滤](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L143) |
| Tushare 统一身份过滤与 `daily_basic` 同日校验 | **身份过滤成立，同日校验部分成立。** 离线验证 `daily`、`daily_basic`、`stock_basic`、`fina_indicator`、`income` 均从混合响应中剔除空值身份，拒绝缺身份列、全空身份和异证券。正常同日的 PE 22 被采用，单条前一交易日 PE 55 被丢弃。日期判断只比较首个匹配证券行的字符串，异日前置会使后续同日行被丢弃。另用主表 `trade_date=None`、辅表缺 `trade_date` 复现两侧都变成 `"None"`，结果仍带 PE 55 和 `as_of="None--"`。 [日线与估值](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L59) · [公司资料](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L129) · [财报主表](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L158) · [利润表](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L210) · [身份过滤函数](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L261) |
| 缓存 upsert 不旧覆盖新 | **不成立。** SQLite 比较写入时的 `time.time()`，行情观测时间 `as_of` 未进入比较。先写 10:00 的价格 200，再写迟到的 09:59 价格 100，热读实测返回 100。 [upsert](../gateway/yanzhi_gateway/cache.py#L67) |
| 时点未知降级 | **行情核对层成立。** 同日一侧仅有日期、两侧仅有日期或两侧时点均为空时，价格一致均实测返回 `partial` 和 `time_note`，价格徽标为灰色「价格已核对（时点未知）」。报告整体状态另按模块可用性与来源降级决定。东财行情仍用请求日填 `as_of`，模拟 11 月 23 日盘前收到上一交易日报价，与 11 月 20 日收盘同价数据仍返回 `as_of_mismatch`。 [时点解析与核对结果](../gateway/yanzhi_gateway/crosscheck.py#L124) · [价格徽标](../gateway/yanzhi_gateway/report.py#L421) · [报告状态](../gateway/yanzhi_gateway/report.py#L256) · [东财行情时点](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L77) |
| flow 字段 5 秒规则 | **已知时差时成立，未知时点仍可误报。** 实测恰好 5 秒仍比成交量、成交额、换手率，5.001 秒和 30 秒只比本样本中的价格。单边只有日期或时点为空时，同一组累计值差异仍产生三项 `conflict`，因为时差未知时三个字段仍参与比较。 [5 秒阈值与冲突判定](../gateway/yanzhi_gateway/crosscheck.py#L140) |

在 `gateway` 设 `PYTHONPATH=.` 后运行一次 `../.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider`，退出码 1，结果为 **38 passed, 9 errors in 2.88s**。9 项均在 `tmp_path` 初始化时遇到默认临时目录的 `WinError 5`，测试主体未运行。表中反例另用禁用网络连接的离线替身报文和独立 SQLite 文件核实。
