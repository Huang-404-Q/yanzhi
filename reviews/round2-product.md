# 研值 YanZhi 第二轮产品审查

复核首轮 20 项，**1 FIXED / 18 PARTIAL / 1 NOT FIXED**。本轮未复现达到 P0 的问题，确认 10 组剩余 P1。优先处理默认双源链路的日期崩溃、覆盖计数将冲突算作通过，以及聊天把真实备用行情标成演示数据。

审查范围为 README、规划、Skill、两条命令、演示及 live 样例与 `report.py`。逐项阅读首轮审查后，离线解析样例 HTML，并用内存缓存、fixture 和模拟供应商回包复验关键分支。宿主安装、模型实际输出和浏览器窄屏布局未运行。审查期间工作区有同步更新，计数以生成于 2026-11-23 14:51 的 live 样例为准。 [首轮审查](round1-product.md) · [live 样例](../reports/600519-live.html#L127)

## 首轮逐项复核

| 首轮编号 | 判定 | 本轮证据 |
| --- | --- | --- |
| P0-01 演示报价被当成真实行情 | **FIXED** | 显式 fixture 与模拟自动依赖回退均生成演示标题、价格前横幅、块内标签和演示页脚。默认演示文件名带 `demo-`。Skill 对 fixture 强制首行标识，真实降级误标见本轮 P1-02。 [演示首屏](../reports/600519-demo.html#L83) · [命名与回执](../gateway/yanzhi_gateway/report.py#L706) · [Skill](../skills/stock-snapshot/SKILL.md#L13) |
| P0-02 财报异口径比较 | **PARTIAL** | 按指标 ID、定义及期间核对。离线复验普通净利润与归母净利润无重叠，基本 EPS 与标记为摊薄的回退定义被跳过。模拟两源定义相同、单位不同仍得 `ok`。回退列作为主源展示时仍套用规范指标名。前者是防御缺口，现有 live 样例未见异单位输入。 [财报比较](../gateway/yanzhi_gateway/crosscheck.py#L209) · [财报表](../gateway/yanzhi_gateway/report.py#L523) |
| P1-01 校验覆盖范围 | **PARTIAL** | live 新增表内覆盖计数和可展开字段清单。实际为行情 7/12、财报 16/28。空值和冲突输入会使计数失真，核心财报项的未覆盖原因仍未列全。 [校验卡及明细](../reports/600519-live.html#L95) · [行情计数](../gateway/yanzhi_gateway/report.py#L473) · [财报计数](../gateway/yanzhi_gateway/report.py#L531) |
| P1-02 时点与冲突上下文 | **PARTIAL** | 带偏移时点相差 5.5 小时返回 `time_mismatch`，冲突有容差和价格徽标。仅日期与带偏移时点混用仍会中断生成。次源不可比时仍停止尝试，冲突表缺双方完整证据。 [报告取数](../gateway/yanzhi_gateway/report.py#L218) · [冲突表](../gateway/yanzhi_gateway/report.py#L572) |
| P1-03 报价与估值口径 | **PARTIAL** | HTML 区分 `close` 和盘中价格、TTM 和动态 PE。腾讯 `pe_kind=unknown` 仍被标成「市盈率(动)」。 [报价标题](../gateway/yanzhi_gateway/report.py#L301) · [估值渲染](../gateway/yanzhi_gateway/report.py#L462) · [live 行情](../reports/600519-live.html#L105) |
| P1-04 从展示值定位出处 | **PARTIAL** | 财报新增原列和指标定义的展开区，页尾增加失败记录与缓存状态。行情和公司资料仍无从数字定位原记录的入口，抓取时刻、缓存读取时刻和有效参数未出现在证据表。 [财报映射](../gateway/yanzhi_gateway/report.py#L560) · [出处表](../gateway/yanzhi_gateway/report.py#L379) |
| P1-05 摘要边界 | **PARTIAL** | 双摘要已拆分，财报期数和失败入账，README 与 HTML 均排除模型回答。两份不同次源值和时点的冲突可得到相同证据摘要。HTML 的摘要说明遗漏参数与失败状态。 [README 摘要](../README.md#L103) · [HTML 摘要](../reports/600519-live.html#L123) |
| P1-06 并行运行边界 | **PARTIAL** | 反序、热缓存复验双摘要不变。并发交错重置仍清除前一轮记录，另一轮可取到混合清单。 [Skill 流程](../skills/stock-snapshot/SKILL.md#L27) · [报告取数](../gateway/yanzhi_gateway/report.py#L218) |
| P1-07 财报单位与期间 | **PARTIAL** | HTML 取消前 12 项截断，说明累计流量与期末值，标出列期末日期及 EPS 单位。金额行头仍写「元」而单元格用亿元，Skill 仍混用元与亿元，并把整张表称作累计口径。 [live 财报](../reports/600519-live.html#L113) · [Skill 财报模板](../skills/stock-snapshot/SKILL.md#L60) · [Skill 单位规则](../skills/stock-snapshot/SKILL.md#L99) |
| P1-08 各模块降级与失败 | **PARTIAL** | 模块独立标注换源、失败、过期及空响应，CLI 区分三种结果并返回不同退出码。缓存校验没有标原核对时间或「本次未复核」，空或失败模块的校验卡仍可能写「未配置第二源」。 [模块状态](../gateway/yanzhi_gateway/report.py#L238) · [校验卡](../gateway/yanzhi_gateway/report.py#L359) · [CLI 回执](../gateway/yanzhi_gateway/report.py#L714) |
| P1-09 Skill 发送前自检 | **PARTIAL** | 已加硬规则自检及错误停写。自检仍未要求逐值回查证券、期间、字段、原值和换算，固定日期及无比较基准的估值定位仍在模板，真实降级仍被要求标成演示。 [Skill 硬规则与自检](../skills/stock-snapshot/SKILL.md#L10) · [Skill 模板](../skills/stock-snapshot/SKILL.md#L38) |
| P1-10 Codex 可用性披露 | **NOT FIXED** | 安装段明示实验性和插件根未实测，首屏主张仍是「装进 Claude Code 和 Codex」「一份插件全端可用」「都能装」。规划宣传仍含 Cursor。商店 manifest 与宿主安装未纳入本轮核验。 [README 首屏](../README.md#L3) · [安装](../README.md#L37) · [规划](../金融助手插件-调研与规划-v1.md#L187) |
| P1-11 首次使用诊断 | **PARTIAL** | 增加 PowerShell fixture、腾讯、auto 三级示例和状态说明。独立 CLI 测不到宿主 MCP，`sina` 仍列在文档及 CLI 中，离线调用选择器复现 `unknown adapter`。安装和开发示例仍指向不同位置的虚拟环境。 [README 安装](../README.md#L46) · [首次使用](../README.md#L154) · [CLI 参数](../gateway/yanzhi_gateway/report.py#L683) |
| P1-12 数据源实际覆盖与限流 | **PARTIAL** | README 列出 5 个可比较财报指标、可选 token、换源和缓存边界。仍无按模块列主源、候选源和单源情形的能力表，且「不作为唯一数据来源」与腾讯单源示例冲突。限流恢复时间缺少适用条件。 [README 状态](../README.md#L17) · [首次使用与限制](../README.md#L154) |
| P1-13 A 股与证券边界 | **PARTIAL** | 网关保留显式市场，离线确认拒绝 `SH000001` 和 `SZ600519`。命令只写六位数字及可选后缀，存在摘掉显式前缀后改查的路径。README 覆盖范围仍靠后，规划将后续功能写成开箱即用。 [速览命令](../commands/stock.md#L8) · [报告命令](../commands/report.md#L8) · [规划](../金融助手插件-调研与规划-v1.md#L180) |
| P1-14 成本与本地隐私 | **PARTIAL** | README 明示低于 ¥1 是未测目标，当前实现是缓存和按需取数。规划宣传仍打勾写「单次 < ¥1」，并声称「数据默认不出本机」。本地 HTML、远程取数和聊天宿主的边界未一起说明。 [README 限制](../README.md#L178) · [规划卖点及物料](../金融助手插件-调研与规划-v1.md#L194) |
| P2-01 首屏可用性 | **PARTIAL** | 样例报价旁加时点和已核对提示，主要异常进入折叠详情。仍用 `tencent` 标来源和「元」标每股价格，公司资料降级直接复用偏长的原始技术文案。 [live 首屏](../reports/600519-live.html#L85) |
| P2-02 窄屏表格 | **PARTIAL** | 已加可聚焦横滚区、显式滚动提示、单位说明和打印样式。长表横滚时指标列未固定，窄屏结论基于静态结构。 [样例样式](../reports/600519-live.html#L62) · [财报表](../reports/600519-live.html#L113) |
| P2-03 分享、打印与历史保留 | **PARTIAL** | HTML 自包含，默认文件名加分钟与演示标识，并补了打印规则。相同证券同一分钟仍可覆盖。README 没有直达两份样例的入口，分享附件仍缺可定位的源记录及完整证据。 [README 报告](../README.md#L68) · [文件名](../gateway/yanzhi_gateway/report.py#L706) |
| P2-04 宣传与验收证据对齐 | **PARTIAL** | README 与规划 POC 均列 43 个测试，并把 MCP 握手列为单项。规划仍写「第一轮……的问题已修」，宣传草案仍含无基准的「80%」和逐字复跑说法。 [README 验证范围](../README.md#L24) · [规划草案](../金融助手插件-调研与规划-v1.md#L222) · [POC 记录](../金融助手插件-调研与规划-v1.md#L342) |

## 剩余 P1

### P1-01 默认模式可在两个行情源都返回数据后中断（新）

离线用实际回包时间形态模拟同日东财 `2026-11-23` 和腾讯 `2026-11-23T15:00:00+08:00`，经 `build_snapshot` 复现 `TypeError: can't subtract offset-naive and offset-aware datetimes`。默认链路在输出 `status:` 前抛错，用户拿不到简报或诊断页。两源均给完整时点时，同日 09:30 和 15:00 已能正确拒比。 [默认用法](../README.md#L154) · [取数入口](../gateway/yanzhi_gateway/report.py#L218) · [时间比较](../gateway/yanzhi_gateway/crosscheck.py#L134)

验收时把交易日、实际报价时点和抓取时间分开。仅有日期时给出具体未比较原因并继续试可比次源，主源数据仍可展示。覆盖日期与有偏移时间、缺时点、同日不同阶段及全源失败四种场景。

### P1-02 聊天把真实备用行情标为演示，自检仍可放行错值

live 样例显示东财不可用后由腾讯供数，并由新浪核对价格。Skill 只要看到 `degraded: true` 就要求首行写「演示数据 · 非真实行情」，真实备用源、过期缓存和仅公司资料降级都会触发同一句。模板仍要求估值大致位置，且嵌有固定行情日期和财报期。只检查每个数字是否带来源，无法约束日期、口径与数字是否对应。 [live 首屏](../reports/600519-live.html#L85) · [Skill 硬规则](../skills/stock-snapshot/SKILL.md#L10) · [Skill 模板](../skills/stock-snapshot/SKILL.md#L38)

按模块及来源生成标识，fixture、真实换源和过期分别写清。验收时要求逐项回查证券键、期间、源字段、原值及换算，无基准时省略相对估值判断。用真实降级、混合 fixture、错期、空值及无比较基准的离线输入检查发送前回退。

### P1-03 覆盖分母算入空格，分歧被计作通过

14:51 live 行情卡写 8 项一致，其中成交量未展示。表内是 **7/12**，其余 5 项为换手率、PE、PB、总市值和流通市值，PE 的口径待确认未列入未覆盖清单。财报为 **16/28**，另外 12 格来自营收、归母净利润和毛利率各 4 期，卡片却只写「1 项未覆盖或口径不同」。截至本轮模板，行情分母固定 12，财报分母按行列乘积，两者都直接用 `checked` 计通过。最小离线反例中，行情仅有一个有值的价格且冲突，渲染为「12 项，其中 1 项通过」。财报一格有值且冲突、一格为空，渲染为「2 格，其中 1 格通过」。 [live 校验及两表](../reports/600519-live.html#L95) · [首屏文案](../gateway/yanzhi_gateway/report.py#L200) · [行情计数](../gateway/yanzhi_gateway/report.py#L473) · [财报计数](../gateway/yanzhi_gateway/report.py#L531)

用展示的非空字段和单元格计算分母，分别数已比较、容差内一致和冲突。逐格说明次源缺值、未纳入、口径不同和期间不重叠。表外成交量单列。设定 HTML 和聊天同一计数口径，表头可写「核对 7/12，7 项在容差内一致」。

### P1-04 冲突值可见，来源、时点及缓存证据仍需拼接

冲突表已展示两值、相对差及容差，价格旁有分歧徽标。模拟价格冲突时，表内仍只有「主源」「次级源」，报价行无元/股，期间显示 `—`，次源时点放在表外。原字段、原始单位、抓取时间和可核对入口无从该行定位。热缓存取回相同证据时，首屏仍可显示「价格已核对」，缺少原核对时刻及「本次未复核」。当行情获取失败，空的校验信息还可被渲染为「未配置第二源」。 [价格徽标](../gateway/yanzhi_gateway/report.py#L411) · [冲突证据](../gateway/yanzhi_gateway/report.py#L572) · [出处表](../gateway/yanzhi_gateway/report.py#L379) · [README 出处承诺](../README.md#L76)

让每条冲突带两源名称、实际时点或报告期、原字段、单位、换算后值和容差，行情和财报提供对应的核对入口。保留最近一次校验时点，并用明确的失败、过期或缓存文案解释本次状态。

### P1-05 估值及财报标签会改变实际指标含义

腾讯的未知 PE 口径被 HTML 转写为动态 PE，live 直接展示「市盈率(动)」。新浪财报作为备用主源时，模拟输入保留摊薄原列和回退定义，财报主表仍写「基本每股收益」，只有展开区可看到原列。比较器通过定义字符串拒绝已标识的回退列，但离线同定义、不同显式单位的 EPS 仍得到 `ok`。报告金额表头「元」与单元格「亿元」不一致，Skill 模板也未区分期末资产负债率与累计收入。 [估值标签](../gateway/yanzhi_gateway/report.py#L462) · [财报标签与映射](../gateway/yanzhi_gateway/report.py#L523) · [Sina 回退列](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L157) · [Skill 财报](../skills/stock-snapshot/SKILL.md#L60)

按实际定义和原始列标「口径待确认的 PE」「摊薄每股收益」等标签。财报比较同时核对单位或明确归一化，展示单位跟单元格一致，同期列分别说明累计及期末含义。把基本与摊薄、期末与累计、不同单位的同数字加入离线验收。

### P1-06 证据摘要不能辨别已展示的不同冲突（新反例）

主源价格固定为 100，次源分别为 90 与约 111.1111，按当前相对差公式均为 10%。内存生成的两份报告展示不同的次源值和次源时点，`data_digest` 与 `evidence_digest` 都相同。证据哈希记录冲突字段和相对差，省略两值、次源时点、容差及通过字段集。HTML 还说「两个值就会不同」，读者很难判断它描述的是跨运行变化还是两个摘要之间的比较。自然语言触发的报告分支只要求返回单个 `digest`，和显式命令的双摘要回执不一致。 [证据哈希](../gateway/yanzhi_gateway/provenance.py#L75) · [HTML 摘要](../reports/600519-live.html#L123) · [Skill 报告回执](../skills/stock-snapshot/SKILL.md#L85) · [显式命令回执](../commands/report.md#L16)

统一说明如下。主数据及有效请求和失败状态一致时，数据摘要用于同组输入比对。证据摘要说明额外纳入的可审计字段。按同一份证据计算并渲染摘要，回执始终给 `run_id` 和两份摘要，保证次源值或时点改变能被验证者发现。

### P1-07 单次聊天的双摘要可串到另一运行

内存演示 A 重置并取行情，B 重置并取公司资料，A 再取财报。A 随后读到 B 的 `run_id`，清单只有公司资料和财报，却标为 `complete=true`。当前 Skill 拿到重置返回的 ID 后，后续调用不携带它，自检也不核对 ID 或预期三项调用。读者无法把摘要和本次速览可靠对应。 [Skill 执行流程](../skills/stock-snapshot/SKILL.md#L25) · [清单重置](../gateway/yanzhi_gateway/server.py#L180)

按运行 ID 隔离调用和失败，返回前核对运行 ID、证券及预期调用。用交错重置验收两次速览各自的完整性，并保留已通过的顺序无关性测试。

### P1-08 命令参数可能丢掉用户显式指定的交易所

两个命令都要求取第一个六位数字，只明确保留后缀。离线验证 `SH000001` 会被网关明确拒绝，截取为 `000001` 后却正常解析为 `000001.SZ`，即请求指数时可能带回平安银行。类似地，`SZ600519` 截取后解析为 `600519.SH`。这是命令文本可导出的错误路径，宿主实际解析未验证。 [README 证券承诺](../README.md#L21) · [速览命令](../commands/stock.md#L8) · [报告命令](../commands/report.md#L8)

要求完整传递原证券标识，前缀和后缀都由同一解析器验证。未支持的格式、多个候选或冲突标识应返回可行动的错误，验收时同时覆盖以上两个反例和前导零股票。

### P1-09 README 首次使用会把 CLI 成功误读为宿主成功

首页仍承诺两端能装，安装段同时披露 Codex 未实测。第一条自检是独立 `yanzhi-report`，直接调用 Python 网关，既未加载宿主插件也未验证 MCP stdio。另有无效的 `sina` 选项，两套报告命令写法分别依赖默认输出和固定路径，Skill 分支还默认安装 tushare extra。安装段也未说明首次下载依赖后才能离线跑 fixture。 [README 首屏与安装](../README.md#L3) · [首次使用](../README.md#L154) · [报告取数](../gateway/yanzhi_gateway/report.py#L218) · [报告命令](../commands/report.md#L10) · [Skill 报告分支](../skills/stock-snapshot/SKILL.md#L85)

首屏给出各宿主的已验证层级。给独立 CLI、MCP 握手、宿主命令各自的最短路径和预期结果，标明准备依赖与离线运行的分界。同步报告入口与适配器选项，区分部分报告的退出码和诊断页回执。

### P1-10 覆盖、成本与隐私的宣传超出当前可验收能力

产品实际交付是按代码查单只 A 股的行情、资料和财报摘要。当前 live 样例里，巨潮只提供资料，财报营收和归母净利润没有被双源核对，腾讯可单独提供行情。规划的「开箱即用」还列龙虎榜、公告、解禁、ETF 等，宣传打勾写单次低于 ¥1，正文声称数据默认不出本机。本地生成 HTML 的程序直接取数和渲染，联网模式调用远程来源，聊天由宿主处理工具结果。三者的运行成本及数据去向需要分别披露。 [README 数据源及限制](../README.md#L169) · [live 覆盖](../reports/600519-live.html#L100) · [规划卖点与首屏草案](../金融助手插件-调研与规划-v1.md#L180) · [生成器](../gateway/yanzhi_gateway/report.py#L218)

在首次使用旁给出按模块的可用来源、默认双源可比项、单源回退和可选 token 条件。宣传材料标清当前交付、待实测目标和规划功能。说明本地渲染不调用模型，远程数据源和宿主聊天各有独立的数据传输和费用边界。
