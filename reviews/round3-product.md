# 研值 YanZhi 第三轮产品复核

第二轮 10 项结论为 **1 FIXED、7 PARTIAL、2 STILL BROKEN**。本轮确认 **9 项 P1，0 项 P0**。

离线核验两份 2026-11-23 15:04 的 HTML 样例、命令与 Skill 文本、网关实现和模拟回包。现有 47 项测试通过。宿主实际安装、命令解析和模型输出未运行，涉及这些入口的结论以文档或工具行为为依据。 [第二轮复核](round2-product.md) · [演示样例](../reports/600519-demo.html#L83) · [live 样例](../reports/600519-live.html#L85)

- **P1-01 · PARTIAL｜只有交易日期的行情仍被当作已核对。** 同日日期与带时区时点混用不再崩溃。两边均有时点且差距过大时，确实会尝试下一家。离线用东财式 `2026-11-23` 对腾讯式 `2026-11-23T15:00:00+08:00`，仍把价格计入 `checked`，停止查找次源，并在首屏显示「价格已核对」。用户需要展开明细才知道至少一边缺实际报价时间。 [东财时间字段](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L81) · [比较器](../gateway/yanzhi_gateway/crosscheck.py#L140) · [次源选择](../gateway/yanzhi_gateway/adapters/multi.py#L68) · [价格徽标](../gateway/yanzhi_gateway/report.py#L421)

- **P1-02 · PARTIAL｜演示与真实降级已分开，聊天自检仍漏掉错期和值的对应关系。** 演示页在报价前标明「演示数据」，live 首屏将腾讯行情、巨潮公司资料标为真实换源。Skill 也已按 `fixture` 和真实降级分支。聊天模板仍填有固定行情日期和财报期，并要求描述估值「大致位置」却未给比较基准。发送前自检只要求有来源，未要求逐项核对证券、日期、字段、原值与换算，因而无法拦住来源标签齐全的错期值。 [演示首屏](../reports/600519-demo.html#L83) · [live 首屏](../reports/600519-live.html#L85) · [Skill 降级与自检](../skills/stock-snapshot/SKILL.md#L13) · [聊天模板](../skills/stock-snapshot/SKILL.md#L44)

- **P1-03 · PARTIAL｜「参与核对」已区分于通过，分母和首屏覆盖仍失真。** 演示页为行情 0/12、财报 0/32，live 表内为 7/12、16/28。live 首屏行情写「8 项一致」，含表外成交量，却漏列未核对的 PE。财报首屏写「1 项未覆盖或口径不同」，表内实际有 12 格未比较，涉及营收、归母净利润、毛利率各 4 期。离线只提供一个有值且冲突的价格，表头仍写 1/12「参与」；财报一格有值、一格为空仍写 1/2。「参与」措辞准确，分母仍计空值。 [live 校验卡和明细](../reports/600519-live.html#L95) · [live 行情](../reports/600519-live.html#L105) · [live 财报](../reports/600519-live.html#L113) · [行情分母](../gateway/yanzhi_gateway/report.py#L489) · [财报分母](../gateway/yanzhi_gateway/report.py#L548)

- **P1-04 · PARTIAL｜冲突表带双方来源和时点，缓存仍沿用「价格已核对」。** 两份样例没有冲突表。用价格冲突回包触发后，表注确实列出双方供应商与时间。报价冲突行仍缺元/股、双方原字段和可定位的原始记录。离线热缓存未再次触达供应商，首屏仍显示「价格已核对」，且不写原核对时点。行情或财报模块取数失败时，校验卡还可能写「未配置第二源」。 [冲突表](../gateway/yanzhi_gateway/report.py#L589) · [缓存读回](../gateway/yanzhi_gateway/server.py#L76) · [首屏校验卡](../gateway/yanzhi_gateway/report.py#L367) · [徽标](../gateway/yanzhi_gateway/report.py#L421)

- **P1-05 · PARTIAL｜财报显示单位与行名不一致，聊天仍把期末值写成累计。** live 的未知 PE 已标成「口径待确认」，HTML 已区分累计收入、利润、EPS 与期末资产负债率。两份 HTML 的营收和归母净利润行仍标「元」，单元格用「亿元」。Skill 同时要求换算并沿用「元」行名，还把期末资产负债率归入累计。离线比较同定义、同数值的 EPS，单位为元/股和美元/股时仍返回 `ok`。新浪模拟回包含配置中的摊薄 EPS 列及数值，适配器因用指标 ID 查原列而丢弃该值。 [演示财报](../reports/600519-demo.html#L113) · [live PE 与财报](../reports/600519-live.html#L105) · [聊天单位](../skills/stock-snapshot/SKILL.md#L62) · [比较器](../gateway/yanzhi_gateway/crosscheck.py#L237) · [新浪备用列](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L202)

- **P1-06 · PARTIAL｜双摘要用途已分开，已展示的核对失败原因仍无法由摘要区分。** 离线固定主源价格 100，次源改为 90 或约 111.1111，两次相对差均为 10%。调整次源值或次源时点都会改变 `evidence_digest`，`data_digest` 保持一致。报告工具已返回双摘要和 `run_id`，聊天回执只要求转述路径与双摘要。同一候选次源分别超时和限流时，HTML 展示不同的未核对原因，两份证据摘要却相同。HTML 还将 `data_digest` 的范围写成「只覆盖数据、来源与数据时间」，实际也纳入有效参数和工具失败状态。 [HTML 摘要说明](../reports/600519-live.html#L123) · [证据哈希字段](../gateway/yanzhi_gateway/provenance.py#L71) · [数据摘要输入](../gateway/yanzhi_gateway/provenance.py#L165) · [报告工具回执](../gateway/yanzhi_gateway/server.py#L228) · [聊天回执](../commands/report.md#L24)

- **P1-07 · STILL BROKEN｜交错运行仍会串清单。** 离线复现 A 重置并取行情，B 重置并取公司资料，A 再取财报。A 读到 B 的 `run_id`，清单只含公司资料与财报，却标为 `complete=true`。README 已披露共用进程的限制，Skill 仍未核对预期运行 ID 和三项调用，聊天可把另一轮摘要附在当前速览中。 [README 限制](../README.md#L179) · [Skill 调用流程](../skills/stock-snapshot/SKILL.md#L29) · [网关清单](../gateway/yanzhi_gateway/server.py#L239) · [完整性判定](../gateway/yanzhi_gateway/provenance.py#L195)

- **P1-08 · FIXED。** 两条命令改为取证券 token，显式保留交易所后缀，示例也保留前缀。离线验证 `600519.SH` 和 `SZ000001` 保留市场与前导零，`SH000001`、`SZ600519`、`600519.SZ` 被网关拒绝。 [速览命令](../commands/stock.md#L8) · [报告命令](../commands/report.md#L8) · [证券解析](../gateway/yanzhi_gateway/utils.py#L33)

- **P1-09 · PARTIAL｜首次自检仍声称验证 MCP，Codex 安装承诺仍先于实测边界。** `sina` 选择器已可用，报告命令优先走 `generate_report`。README 首屏仍写「一份插件全端可用」「都能装」，命令仍写两端通用，安装段却说明 Codex 整体未实机验证。首条自检仍注释「确认安装、MCP」，实际只运行报告 CLI。离线模拟真实备源补齐三项时，生成器仍返回 `partial`，报告命令却把这个状态定义为「部分模块失败」，可能把成功换源误报为模块缺失。 [README 首屏](../README.md#L3) · [Codex 安装](../README.md#L37) · [自检示例](../README.md#L154) · [报告命令](../commands/report.md#L24) · [报告状态判定](../gateway/yanzhi_gateway/report.py#L256)

- **P1-10 · STILL BROKEN｜覆盖、成本和数据去向的披露仍相互冲突。** README 已说明 A 股范围和 ¥1 为未实测目标，但一处给出腾讯单源命令，一处称腾讯和新浪「不作为唯一数据来源」，且未按行情、公司资料、财报列出可用备源及单源边界。live 由腾讯供给行情、巨潮供给公司资料，营收与归母净利润均未被双源核对。规划宣传草案仍打勾标「单次 < ¥1」，卖点把龙虎榜、公告、解禁等写成「开箱即用」，并声称数据默认不出本机。当前 HTML 由本地程序生成，联网模式请求外部数据源，聊天由安装宿主接收工具结果。使用者从现有披露无法判断这几条路径各自的数据去向与成本。 [首次使用与已知限制](../README.md#L154) · [live 数据来源与核对](../reports/600519-live.html#L100) · [规划卖点及宣传草案](../金融助手插件-调研与规划-v1.md#L180) · [网关取数与渲染](../gateway/yanzhi_gateway/report.py#L218)
