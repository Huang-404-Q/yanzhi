# 财报解读第六轮确认（UX）

**本项未通过，0 P0 / 2 P1。** 整轮通过须同时达到 0 P0 和 0 P1。离线运行 59 项网关测试，全部通过。复现使用模拟上游和临时 SQLite，聊天输出按命令与 skill 的规则核对，未实测宿主渲染。 [定级标准](TRUST-PYRAMID.md#L20) · [第五轮 UX](skill-earnings-r5-ux.md)

## 第五轮问题复核

### P1-3 已关闭 · 渲染能力未知时输出宽表

当前规则要求宽度未知时默认使用两行式。按全宽字符占两列计，四条例行分别为 34、20、23、28 列，均在 40 列内。 [窄屏规则](../skills/earnings-review/SKILL.md#L147)

### P1-5 仍可复现 · 复用第五轮缓存时仍丢失跳过报告期的提示

模拟东财同时返回 `20251130`、`20250930`、`20250630`。新取数及其后的缓存命中均返回 `as_of=20250930` 和 `ignored_periods=["20251130"]`，当前流程明确要求向读者解释跳过原因。 [东财回包](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L222) · [跳过日期提示](../skills/earnings-review/SKILL.md#L70)

复现升级路径时，将同一回包按第五轮格式去掉缓存载荷的 `data.ignored_periods` 和 `fields.ignored_periods`，以财报有效期写入临时 SQLite 的 `financials:600519.SH:akshare@v3[akshare]:p8`。第五、六轮使用同一 `v3` 键。调用 `get_financials("600519", 8)` 得到 `cache_state=hit`、`degraded=false` 和 `as_of=20250930`，两处 `ignored_periods` 均缺失。跳过日期的提示无法生成，首屏仍会把 `20250930` 写为「本次数据源返回的最新报告期」。 [第五轮缓存版本与键](skill-earnings-r5-ux.log#L484) · [第五轮财报载荷](skill-earnings-r5-ux.log#L1465) · [当前缓存读取](../gateway/yanzhi_gateway/server.py#L60) · [首屏模板](../skills/earnings-review/SKILL.md#L78)

### P1-7 仍可复现 · 前缀或后缀请求在单项故障时触发身份停止条件

使用空的临时缓存，模拟东财财报及公司资料可用，仅让行情抛出 `AdapterError`。按命令对 `SH600519` 同轮调用三项工具，财报、行情错误、资料依次返回 `600519`、`SH600519`、`600519`。请求 `600519.SH` 时得到同样的格式差异。两个清单均为 `consistent=true`、`failures=1`，按规范化证券身份比较也一致。裸码 `600519` 的故障对照组回传三个相同代码。 [命令前置检查](../commands/earnings.md#L8) · [错误回显](../gateway/yanzhi_gateway/server.py#L212)

skill 要求三份代码有差异即停止，流程要求行情单项故障时继续输出财报。对复现的回包逐字段执行前置检查会先触发停止条件，阻断身份已验证、符合合并口径和标准报告期要求的财报输出。 [身份硬规则](../skills/earnings-review/SKILL.md#L37) · [部分失败分支](../skills/earnings-review/SKILL.md#L68)

## P2 记录

流程已要求解释新回包中的跳过日期。首屏可把「最新报告期」写得更具体，例如「本次可用的最新标准报告期」。宿主实际折行效果本轮未验证。 [首屏模板](../skills/earnings-review/SKILL.md#L78) · [窄屏规则](../skills/earnings-review/SKILL.md#L147)
