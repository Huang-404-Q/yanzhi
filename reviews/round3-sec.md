# 研值 YanZhi 第三轮安全复核

确认 **7 项仍有实际影响的 P1**。未发现 P0。第二轮 9 项中，2 项 FIXED、6 项 PARTIAL、1 项 STILL BROKEN。复核使用当前工作区、本地 SDK 和合成数据，全程离线。

## 第二轮逐项判定

| 第二轮编号 | 判定 | 核验结果 |
| --- | --- | --- |
| R2-P1-01 | FIXED | 校验 `reason` 的所有渲染分支已转义。逐一检查了名称、官网、报告期、数值回退、冲突、溯源、诊断页和 `datetime` 属性的插值。相关回归通过。 [渲染器](../gateway/yanzhi_gateway/report.py#L119-L215) · [回归](../gateway/tests/test_round1_fixes.py#L141-L166) |
| R2-P1-02 | PARTIAL | CLI 已捕获构建、渲染和写入异常。MCP 和报告仍可输出未脱敏的错误内容。见 R3-P1-01。 |
| R2-P1-03 | PARTIAL | `/report` 与 skill 默认走类型化 MCP 参数。MCP 不可用时两者仍提供 shell 字符串模板，宿主上的命令注入未验证，未计入本轮 P1。 [命令](../commands/report.md#L6-L22) · [skill](../skills/stock-snapshot/SKILL.md#L87-L95) |
| R2-P1-04 | STILL BROKEN | 令牌仍以 HTTP POST 明文发送。内存传参及风险披露均已落实。见 R3-P1-02。 |
| R2-P1-05 | PARTIAL | 腾讯、新浪直连行情均拒绝跳转。SDK 路径仍继承自动跳转。见 R3-P1-03。 |
| R2-P1-06 | PARTIAL | 锁文件通过离线检查，报告回退只请求 AKShare extra。启动和构建仍未强制使用锁定依赖。见 R3-P1-04。 |
| R2-P1-07 | PARTIAL | 切换或移除环境变量令牌会改变缓存键。缓存键不反映当前授权状态，分享文案仍缺逐源许可边界。见 R3-P1-05、06。 |
| R2-P1-08 | FIXED | 日期与带时区时间相减导致的报告中断已修复，回归通过。时点不足时仍会给出价格核对标记，见 R3-P1-07。 [比较代码](../gateway/yanzhi_gateway/crosscheck.py#L100-L156) · [回归](../gateway/tests/test_round1_fixes.py#L105-L117) |
| R2-P1-09 | PARTIAL | 不可信文本规则和专用报告工具已落地，结果仍缺统一字段校验，宿主工具权限也未验证。未确认外部文本触发额外工具调用，未计入本轮 P1。 [skill](../skills/stock-snapshot/SKILL.md#L8-L24) · [数据出口](../gateway/yanzhi_gateway/server.py#L115-L133) · [宿主配置](../.codex-plugin/plugin.json#L16-L27) |

第二轮表中沿用的第一轮编号也已复核，仅记录状态。FIXED 为 P1-08。PARTIAL 为 P1-01 至 P1-07、P2-01 至 P2-04、P2-07、P2-08。STILL BROKEN 为 P2-05、P2-06。

## 仍有实际影响的 P1

### R3-P1-01 错误脱敏仍会把凭据内容带入报告和 MCP

离线合成检查确认，Bearer 和 JSON token 两种常见格式仍保留原值。换源把同一脱敏函数的输出写入降级说明及校验理由，网关又将它们缓存并返回，HTML 会照常显示错误内容。错误响应与运行清单还另存原始 `symbol`，绕开文字脱敏。MCP 报告生成的意外异常也会交给 SDK 记录异常栈。对外输出应使用固定错误码和文案，仅记录已规范化的参数，并在缓存读取时丢弃旧的原始错误内容。 [脱敏函数](../gateway/yanzhi_gateway/utils.py#L114-L128) · [换源](../gateway/yanzhi_gateway/adapters/multi.py#L38-L95) · [网关](../gateway/yanzhi_gateway/server.py#L101-L144) · [报告](../gateway/yanzhi_gateway/report.py#L318-L324) · [MCP 入口](../gateway/yanzhi_gateway/server.py#L201-L226) · [MCP SDK](../.venv/Lib/site-packages/mcp/server/mcpserver/server.py#L441-L456)

### R3-P1-02 启用 Tushare 后，请求首跳携带明文令牌

适配器只调用 `pro_api(token=…)`，README 已披露 HTTP 和请求体中的令牌。锁定的 Tushare 1.4.29 仍用 HTTP POST。安装 extra 且设置令牌后，自动模式也可在换源或校验时调用它。路径上的网络观察者或代理可读到令牌。应在服务商 TLS 入口获验证且禁止跳转前停用该网络路径。 [适配器](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L24-L47) · [自动注册](../gateway/yanzhi_gateway/registry.py#L55-L68) · [README](../README.md#L174) · [锁文件](../gateway/uv.lock#L2453-L2468) · [本地 SDK](../.venv/Lib/site-packages/tushare/pro/client.py#L17-L45)

### R3-P1-03 SDK 请求仍能越出配置的数据源边界

腾讯和新浪行情的直连 opener 均拒绝跳转。AKShare 的东财、巨潮和新浪财务仍经 Requests 发出请求，Tushare 亦然，均未禁用自动跳转。若上游返回跳转且部署出站策略允许，请求可到达其他主机，后续响应可被当成原数据源处理。应对 SDK 请求同样禁用跳转，并统一限制出站目标。本轮只核对了源码和本地依赖。 [腾讯](../gateway/yanzhi_gateway/adapters/tencent_adapter.py#L23-L52) · [新浪](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L26-L74) · [AKShare HTTP](../.venv/Lib/site-packages/akshare/utils/http.py#L100-L125) · [新浪财务 SDK](../.venv/Lib/site-packages/akshare/stock/issue/stock_finance_sina.py#L250-L287) · [Requests](../.venv/Lib/site-packages/requests/sessions.py#L557-L572)

### R3-P1-04 插件启动和源码构建可以使用锁外依赖

Claude 和 Codex 的 MCP 启动以及 CLI 回退均使用无 `--locked` 的 `uv run`。锁缺失或与项目配置不符时可以重新解析。README 的 `uv pip install -e` 同样未消费项目锁，干净环境构建 editable 项目时还可以解析锁外的 `hatchling`。应将发布及运行绑定到已验收的安装物与锁定的构建依赖，并在入口拒绝锁状态漂移。 [Claude](../.mcp.json#L3-L15) · [Codex](../.codex-plugin/mcp.json#L3-L15) · [CLI 回退](../commands/report.md#L18-L22) · [安装](../README.md#L49-L56) · [构建配置](../gateway/pyproject.toml#L20-L22)

### R3-P1-05 缓存校验拒绝正常 Tushare 记录，且未覆盖完整结构

网关按市场后缀规范化后将 `600519.SH` 传给适配器，Tushare 将其原样写入 `data.symbol`。缓存却只接受 `600519`。用正常合成日线走真实适配器和 SQLite，重复查询均未命中，上游失败时也无法使用已存记录。此行为增加请求和明文令牌发送次数。读取侧还接受缺少 `data.symbol` 的记录，也未验证后续必读的 `endpoint` 及嵌套证据结构。应按统一证券标识与逐类 schema 在读写两端校验，并对无效条目按缓存未命中处理。 [SQLite 解码](../gateway/yanzhi_gateway/cache.py#L40-L65) · [结构检查](../gateway/yanzhi_gateway/cache.py#L91-L100) · [网关读写](../gateway/yanzhi_gateway/server.py#L46-L129) · [Tushare 结果](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L88-L112)

### R3-P1-06 数据分享和缓存仍缺逐源授权约束

README 一处引导直接发送报告，另一处要求逐源确认授权。HTML 会携带主源值、差异表里的次源值和缓存值，生成入口没有传递逐源分发条件。令牌分键修复了普通账号切换的直接复用，缓存命中仍先于上游授权检查，同一令牌的权限收回不会主动使缓存中的次源核对证据失效。应在分享入口注明逐源许可条件，并对受限数据及其对照证据绑定授权范围及失效策略。源条款和具体账户权益未在线核验。 [分享用法](../README.md#L66-L76) · [授权说明](../README.md#L183-L187) · [报告分歧表](../gateway/yanzhi_gateway/report.py#L589-L620) · [缓存顺序](../gateway/yanzhi_gateway/server.py#L33-L99) · [次源证据](../gateway/yanzhi_gateway/adapters/multi.py#L68-L81)

### R3-P1-07 时点未知的盘中价格仍会显示已核对

默认主源东财把本机抓取日填作行情日期，腾讯提供盘中时刻。日期相同时，比较器照常把价格计入 `checked`。合成数据确认，尽管整体状态已降为 `partial`，报告仍显示绿色「价格已核对」。价格不同时亦可进入分歧表，读者可能把时点差当作来源冲突。应将未知盘中时点标成未比较，并让价格标记采用该结论。 [东财行情](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L59-L83) · [腾讯时点](../gateway/yanzhi_gateway/adapters/tencent_adapter.py#L104-L113) · [比较](../gateway/yanzhi_gateway/crosscheck.py#L140-L205) · [报告标记](../gateway/yanzhi_gateway/report.py#L421-L430)

## 离线验证

本地 Python 3.13.7 跑完 `gateway/tests`，47 项通过。额外检查使用临时 SQLite 与合成 SDK 返回，验证缓存冷暖、错误脱敏及价格核对标记。Python 审计钩子禁止套接字、DNS 和子进程。`uv lock --offline --check --no-cache --no-python-downloads` 通过，解析 84 个包。未执行网络探测、宿主命令注入测试、依赖安装或真实行情抓取。
