# 研值 YanZhi 第四轮产品确认

**（1）未发现 P0。** 结论限于本轮产品复核。离线对照第三轮、README、Skill 和两份 15:15 的样例，并用模拟回包复核分母和冲突。宿主安装与实际聊天输出未实测。 [第三轮](round3-product.md)

**（2）五项尚未全部一致。**

- **演示与降级 · 首屏标识一致，聊天状态仍有偏差。** demo 报价前明示 fixture 为演示，live 披露腾讯行情和巨潮公司资料换源，Skill 的首行规则同样区分。三模块都有数据时，真实换源也可返回 `partial`，Skill 仍要求按模块失败说明。 [demo](../reports/600519-demo.html#L83) · [live](../reports/600519-live.html#L92) · [Skill](../skills/stock-snapshot/SKILL.md#L13) · [报告状态](../gateway/yanzhi_gateway/report.py#L256) · [Skill 回执](../skills/stock-snapshot/SKILL.md#L99)
- **覆盖分母 · 未统一。** demo 行情 0/12、财报 0/32。live 行情从第三轮的 8 项缩到与表内一致的 6 项，表内 6/12，首屏只交代了 3 个未核对项，漏列成交额、换手率、PE。财报 16/28，首屏只报 1 项未覆盖，表内共有 12 格未比较，涉及营收、归母净利润、毛利率各 4 期。模拟中行情只有价格有值仍报 1/12，财报两格一空仍报 1/2。 [demo](../reports/600519-demo.html#L105) · [live](../reports/600519-live.html#L95) · [行情分母](../gateway/yanzhi_gateway/report.py#L491) · [财报分母](../gateway/yanzhi_gateway/report.py#L552)
- **冲突来源与时点 · 部分一致。** 两份样例均未触发冲突。模拟冲突的 HTML 表注确实显示双方来源与数据时点。单方只有交易日期时仍可判为价格冲突，时点不足的提示在折叠明细中。正常命中缓存时首屏沿用「价格已核对」，未注明原核对时点。Skill 的冲突规则也未要求逐值标注双方来源和时点。 [比较器](../gateway/yanzhi_gateway/crosscheck.py#L140) · [冲突表](../gateway/yanzhi_gateway/report.py#L593) · [价格徽标](../gateway/yanzhi_gateway/report.py#L421) · [Skill](../skills/stock-snapshot/SKILL.md#L19)
- **财报单位行头 · HTML 已说明换算，Skill 仍不一致。** 两份 HTML 的营收、归母净利润行头改为「元，按亿/万换算」，单元格明确标「亿元」，表注区分累计与期末。Skill 仍用「（元）」作行头，同时要求展示时换算成亿元，并把期末资产负债率放在统一的「累计口径」标题下。 [demo](../reports/600519-demo.html#L113) · [live](../reports/600519-live.html#L113) · [Skill 模板](../skills/stock-snapshot/SKILL.md#L62) · [Skill 换算规则](../skills/stock-snapshot/SKILL.md#L107)
- **安装承诺 · 未统一。** README 首屏仍称「全端可用」「都能装」，Skill 写两端通用，README 安装段却明确 Codex 尚未实机验证。首次自检的注释仍写「确认安装、MCP」，该命令只运行报告 CLI，段尾已经写明仅验证网关和报告。 [README 首屏](../README.md#L11) · [Codex 安装](../README.md#L48) · [自检](../README.md#L168) · [Skill](../skills/stock-snapshot/SKILL.md#L89)
