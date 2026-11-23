# 研值 YanZhi 第二轮安全与合规审查

未确认 P0。第一轮 16 项中，**1 项 FIXED、10 项 PARTIAL、5 项 NOT FIXED**。当前还有 **9 项 P1**，其中报告 HTML 注入、脱敏绕过、同日行情比较中断及 Tushare 缓存授权边界已用离线合成数据确认。命令参数和 MCP 指令隔离的影响取决于宿主，重定向的影响取决于上游响应和部署出站策略。

审查覆盖网关报告、MCP 服务、适配器、命令、skill、MCP 启动配置与依赖锁，并追溯相关缓存、校验和本地 SDK 实现。离线核验使用 Windows 上的 Python 3.13.7。真实网络、宿主命令展开、服务商授权条款和漏洞公告均未实测或在线核查。 [第一轮审查](round1-sec.md)

## 第一轮逐项复核

| 编号 | 状态 | 本轮证据 |
| --- | --- | --- |
| P1-01 Tushare 凭据落盘和明文传输 | PARTIAL | 显式传 `ts.pro_api(token=…)`，已去掉 `set_token` 调用及无参 SDK 凭据回退。README 已披露 HTTP 请求体含 token，实际传输和自动启用条件仍有风险。见 R2-P1-04。 [适配器](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L24-L43) · [README](../README.md#L167-L175) |
| P1-02 报告命令参数注入 | PARTIAL | `/report` 增加前置格式要求和双引号，文件名由 CLI 派生。宿主前置文本替换与结构化 argv 尚无保障，skill 仍把代码放入命令和输出路径。见 R2-P1-03。 [命令](../commands/report.md#L6-L14) · [skill](../skills/stock-snapshot/SKILL.md#L85-L97) |
| P1-03 MCP 文本隔离 | PARTIAL | skill 明确工具文本不可信，禁止由其触发联网、读文件和执行命令。多个适配器选取固定字段并清洗短文本。宿主侧工具白名单和跨所有结果的类型、长度约束仍未落实。见 R2-P1-09。 [skill](../skills/stock-snapshot/SKILL.md#L8-L23) · [文本清洗](../gateway/yanzhi_gateway/utils.py#L94-L100) |
| P1-04 重定向目标约束 | NOT FIXED | 适配器直接入口补了证券代码解析。行情和 SDK HTTP 客户端依然跟随跳转，缺少目标主机、协议、端口与地址约束。见 R2-P1-05。 [腾讯](../gateway/yanzhi_gateway/adapters/tencent_adapter.py#L37-L46) · [新浪](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L43-L52) · [巨潮](../gateway/yanzhi_gateway/adapters/cninfo_adapter.py#L15-L24) |
| P1-05 异常脱敏 | PARTIAL | 普通键值 token、简单 URL 查询串和简单绝对路径已有遮盖。仍有常见格式漏网，非法输入原文会另行进入工具结果与运行清单。见 R2-P1-02。 [脱敏函数](../gateway/yanzhi_gateway/utils.py#L103-L117) · [网关错误](../gateway/yanzhi_gateway/server.py#L115-L123) |
| P1-06 依赖锁定 | PARTIAL | 新增锁文件与分发件哈希，默认 MCP 和 `/report` 已移除 Tushare extra。启动入口未要求锁定，构建后端仍无版本锁定，skill 仍安装两个 extra。见 R2-P1-06。 [锁文件](../gateway/uv.lock#L2552-L2570) · [MCP](../.mcp.json#L3-L15) · [构建配置](../gateway/pyproject.toml#L20-L22) · [skill](../skills/stock-snapshot/SKILL.md#L85-L91) |
| P1-07 数据授权和分享 | PARTIAL | README 区分代码许可与数据许可，要求对外分发前逐源确认授权。实际分享入口仍用「可直接分享」，逐源授权与缓存隔离不足。见 R2-P1-07。 [README](../README.md#L178-L183) · [命令](../commands/report.md#L6-L23) |
| P1-08 HTML 的降级、演示、过期和失败标识 | FIXED | 三模块分别展示来源、日期、缓存状态及失败说明。过期回退有年龄和上限。主动或回退到 fixture 均触发 HTML 演示提示。 [报告页首](../gateway/yanzhi_gateway/report.py#L254-L309) · [模块状态](../gateway/yanzhi_gateway/report.py#L342-L352) · [过期门槛](../gateway/yanzhi_gateway/server.py#L63-L78) |
| P2-01 响应大小和总耗时 | NOT FIXED | 腾讯和新浪仍无上限地读取响应。东财走 AKShare 全量分页，网关没有跨请求、解析和回退的总预算。 [腾讯](../gateway/yanzhi_gateway/adapters/tencent_adapter.py#L37-L46) · [新浪](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L43-L52) · [东财](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L40-L50) |
| P2-02 报告写入范围 | PARTIAL | CLI 已在抓取和写入前拒绝非法路径型股票参数并返回 2。默认文件名由规范化代码派生，但后续数字仍可混入 Unicode，显式 `--out` 可覆盖进程有权写入的路径，默认同一分钟同标的也会覆盖。 [CLI](../gateway/yanzhi_gateway/report.py#L582-L620) · [解析](../gateway/yanzhi_gateway/utils.py#L33-L78) |
| P2-03 宿主权限范围 | NOT FIXED | Codex 插件仍声明 Read/Write，速览与报告命令未声明工具白名单，报告仍依赖通用 shell。MCP 启动用独立 `args` 项表达项目路径，宿主实际权限与变量展开未验证。 [Codex 配置](../.codex-plugin/plugin.json#L16-L26) · [MCP](../.mcp.json#L3-L15) · [速览命令](../commands/stock.md#L1-L15) |
| P2-04 缓存保留与权限 | PARTIAL | 新增过期回退上限和适配器组合指纹。仍明文保存，使用默认文件权限和可覆盖路径，无自动清除、容量上限或按数据授权账号隔离。 [网关缓存键](../gateway/yanzhi_gateway/server.py#L22-L39) · [缓存实现](../gateway/yanzhi_gateway/cache.py#L13-L38) |
| P2-05 运行清单隔离 | NOT FIXED | `run_id` 会在重置时生成，但清单仍为进程全局。重叠调用可共享条目或彼此清空。同一进程多会话时，查询参数亦可能混入。 [服务初始化](../gateway/yanzhi_gateway/server.py#L20-L24) · [清单工具](../gateway/yanzhi_gateway/server.py#L180-L190) · [清单实现](../gateway/yanzhi_gateway/provenance.py#L113-L147) |
| P2-06 数值格式化中断 | NOT FIXED | 用非数值字符串逐一替换换手率、动态 PE、PB、总股本及流通股本，五处仍分别抛出 `ValueError`。 [行情格式化](../gateway/yanzhi_gateway/report.py#L394-L409) · [档案格式化](../gateway/yanzhi_gateway/report.py#L424-L435) |
| P2-07 估值措辞和分享语境 | PARTIAL | HTML 状态与 README 的受众/用途提示改善分享语境。速览仍要求描述「估值大致位置」而未给比较基准。skill 还把所有 `degraded: true` 标为演示，实时换源与过期真实数据也会被误标。 [README](../README.md#L178-L183) · [skill 硬规则](../skills/stock-snapshot/SKILL.md#L10-L23) · [速览模板](../skills/stock-snapshot/SKILL.md#L38-L43) |
| P2-08 行情归属与时间 | PARTIAL | 腾讯校验响应变量中的市场和代码及正文代码，新浪校验响应变量。东财仍以抓取日标行情时间，腾讯可回退本机日期，新浪日期和时刻直接拼接。混用日期和带时区时间还可中断报告。见 R2-P1-01、08。 [腾讯身份和时间](../gateway/yanzhi_gateway/adapters/tencent_adapter.py#L48-L66) · [腾讯时间回退](../gateway/yanzhi_gateway/adapters/tencent_adapter.py#L118-L123) · [新浪](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L54-L99) · [东财](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L71-L76) |

## 剩余 P1

### R2-P1-01 交叉校验理由可以注入报告 HTML

`cross_note()` 在 `as_of_mismatch`、`time_mismatch` 分支直接返回 `reason`，页首卡片与核对明细将它当 HTML 片段插入。新浪行情把报文日期和时刻直接拼进 `as_of`，跨源日期不一致时，`compare()` 把未验证日期前十个字符放进理由。用合成新浪响应经真实适配器解析、双源比较、网关和报告渲染，HTML 解析器将日期中的惰性测试标记识别成了元素。该路径可改变分享页的呈现，活动内容的可达性未测试。当前 `time_mismatch` 生产器只用计算所得秒数，仍需修正共同渲染缺口。 [新浪日期](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L90-L99) · [校验理由](../gateway/yanzhi_gateway/crosscheck.py#L95-L147) · [返回值](../gateway/yanzhi_gateway/report.py#L197-L212) · [卡片](../gateway/yanzhi_gateway/report.py#L334-L336) · [核对明细](../gateway/yanzhi_gateway/report.py#L515-L525)

统一让理由函数返回纯文本，并在每个 HTML 插值处转义一次。将上游时间解析成明确类型，拒绝畸形值或标记为未知，验收覆盖状态分支、文本、`datetime` 属性与诊断页。复核中，公司名称、官网文本、行业、指标、报告期、冲突明细、降级说明、错误文本和溯源摘要的插值均使用转义或固定格式。官网当前在 HTML 中以转义后的纯文本展示。 [属性转义](../gateway/yanzhi_gateway/report.py#L161-L174) · [档案和财报](../gateway/yanzhi_gateway/report.py#L424-L468) · [冲突与溯源](../gateway/yanzhi_gateway/report.py#L471-L490) · [诊断页](../gateway/yanzhi_gateway/report.py#L542-L579)

### R2-P1-02 第三方错误和原始输入仍可跨输出边界

现有正则会遮盖简单键值、URL 查询串和简单绝对路径，但会保留无标签 token、Bearer 凭据、JSON 字段值、URL 用户信息、UNC 路径、含空格路径的尾部及未匹配的 POSIX 路径。合成标记经 `AdapterError` 进入 MCP 错误，经换源写入成功缓存 payload，并出现在渲染后的报告。工具错误响应和清单还单独保存原始 `symbol`，可绕过对错误文字的脱敏。意外异常也可绕过这些局部捕获，本机 MCP SDK 会把异常栈记录到服务日志，CLI 的构建、渲染和写入缺少统一的安全错误出口。 [正则](../gateway/yanzhi_gateway/utils.py#L103-L117) · [换源](../gateway/yanzhi_gateway/adapters/multi.py#L38-L89) · [缓存与返回](../gateway/yanzhi_gateway/server.py#L57-L123) · [CLI](../gateway/yanzhi_gateway/report.py#L591-L620) · [本地 MCP 源码](../.venv/Lib/site-packages/mcp/server/mcpserver/server.py#L441-L456)

外发错误、降级、校验失败和清单仅输出稳定错误码、固定文案和规范化参数。拒绝的参数用空值或固定标记，缓存读写都校验这些字段，旧记录须按同一规则处理。将需保留的本地诊断限制在受控日志，并测试 stdout、stderr、MCP、缓存和 HTML。

### R2-P1-03 报告仍由助手填充 shell 命令

命令文档的参数校验和双引号降低误用概率，但校验是对助手的文本要求，发生于哪个阶段取决于宿主。若宿主或助手先把原始参数填进 shell 字符串再解析，CLI 内部校验无法保护这一阶段。自然语言 skill 路径还把代码填入未加引号的 `--symbol` 与 `--out`。当前文件证明的是模板到 shell 的信任边界，未验证宿主上的命令执行。 [命令](../commands/report.md#L6-L14) · [skill](../skills/stock-snapshot/SKILL.md#L85-L97) · [CLI](../gateway/yanzhi_gateway/report.py#L582-L612)

让两种入口共用结构化调用，先验证 ASCII 六位代码及允许的交易所后缀，再将值作为单独 argv 或类型化工具参数。由生成器限定并派生报告路径。宿主验收应覆盖合法代码、非法输入、拒绝后的调用次数和写入范围。

### R2-P1-04 Tushare token 仍经 HTTP 发送

适配器已修正内存传参，且 README 明确披露 HTTP 和请求体中的 token。本地及锁定的 Tushare 1.4.29 把 token 放进发往 `http://api.waditu.com/dataapi` 的 POST JSON 请求体。设置 `YANZHI_TUSHARE_TOKEN` 并安装 extra 后，自动模式即可加入该适配器，实际选中时首跳即为明文。被动网络观察者或代理可能读取并复用凭据。Requests 遇到 307、308 会保留请求体，如果上游返回跨主机跳转，token 还可能被送往跳转目标。 [自动注册](../gateway/yanzhi_gateway/registry.py#L50-L63) · [README](../README.md#L167-L175) · [SDK](../.venv/Lib/site-packages/tushare/pro/client.py#L17-L46) · [Requests 跳转](../.venv/Lib/site-packages/requests/sessions.py#L246-L261)

优先使用服务商提供、已核验的 TLS 入口，显式禁止降级和跨主机转发。在安全传输可用之前禁用 Tushare 网络请求。已通过明文链路实际使用的凭据应轮换。

### R2-P1-05 固定入口后的重定向仍可越出数据源边界

正常股票参数只决定固定初始目标的路径或查询参数，巨潮官网字段只进入数据与报告文本。腾讯和新浪行情使用默认 `urlopen`，本地 CPython 允许 HTTP、HTTPS、FTP 跳转。巨潮、新浪财务和东财经 AKShare 使用默认跟随跳转的 Requests。若来源、代理或其他可控制响应的中间环节给出跳转，在出站网络允许的部署中，请求可到达非预期主机或私网，也可将非原始来源响应当作行情解析。没有发送请求或实测内部地址访问。 [腾讯](../gateway/yanzhi_gateway/adapters/tencent_adapter.py#L37-L45) · [新浪](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L43-L51) · [巨潮 SDK](../.venv/Lib/site-packages/akshare/stock/finance/stock_profile_cninfo.py#L40-L63) · [AKShare HTTP](../.venv/Lib/site-packages/akshare/utils/http.py#L100-L125) · [Requests](../.venv/Lib/site-packages/requests/sessions.py#L557-L572)

默认禁止跳转。确需跳转时逐跳限制 HTTPS、主机与端口，限制跳数，并由连接及出站策略拒绝回环、私网、链路本地和其他保留地址。把 SDK 间接请求和代理纳入同一策略。

### R2-P1-06 锁文件存在，启动路径仍会安装或改解依赖

离线 `uv lock --check` 通过。锁文件记录 84 个包条目，包括 83 个 PyPI 包，1,515 个分发件均带 SHA-256。MCP 与 `/report` 仍用无 `--locked` 的 `uv run`，允许重新解析、更新与同步。skill 继续默认请求两个 extra。项目使用 editable 源，PEP 517 构建后端 `hatchling` 未固定且不在锁中。较旧 Python 还可能选中本轮未验证的 AKShare 分支。对当前锁的结构检查不能代表对发布环境或所有分发件的审计。 [MCP](../.mcp.json#L3-L15) · [命令](../commands/report.md#L10-L14) · [skill](../skills/stock-snapshot/SKILL.md#L85-L91) · [构建定义](../gateway/pyproject.toml#L16-L25) · [锁的版本分支](../gateway/uv.lock#L2552-L2570)

发布阶段固定运行、构建及传递依赖和受信包源，并生成可验证安装物。运行入口使用已经验收的环境，要求锁变更可见，避免启动时解析或联网安装。可选 Tushare 统一按需安装，并为支持的 Python 分支分别验收。

### R2-P1-07 授权与再分发边界尚未落地

README 要求逐源确认自动访问、缓存、衍生及再分发，但用法、命令和 skill 仍将输出描述为可直接分享。报告会包含原始值、对照值和缓存值，缺少逐源分发条件。东财单标的缓存未命中时仍先拉全量表，AKShare 虽有分页延迟和重试，网关缺少逐源配额及限流停止策略。源条款与实际许可无离线核验证据。 [README 用法](../README.md#L66-L79) · [README 边界](../README.md#L178-L183) · [报告命令](../commands/report.md#L6-L23) · [东财](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L40-L50) · [SDK 分页](../.venv/Lib/site-packages/akshare/utils/func.py#L30-L66)

另有已确认的缓存身份缺口。使用合成 Tushare 结果预热缓存后，将同一缓存切换到无 token 或不同 token 的显式 Tushare 模式，工具仍返回同一条记录。原因是键只看适配器名、证券和变体，命中发生在 `_pro()` 凭据检查之前。风险涉及启用了该源且复用缓存的账号切换、凭据撤销或共享路径部署。 [网关缓存键与先读顺序](../gateway/yanzhi_gateway/server.py#L30-L64) · [Tushare 凭据检查](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L24-L47) · [写入位置配置](../gateway/yanzhi_gateway/cache.py#L13-L23)

核实五个数据源的自动访问、缓存、衍生、署名、商业使用和分发范围。按主体与许可划分缓存，先验证授权再读缓存，凭据撤销后使对应缓存失效。报告入口及分享表述应反映每个来源的许可，限流时执行逐源预算与停止策略。

### R2-P1-08 正常同日行情可使默认报告中断

东财给行情填日期字符串，腾讯给有效盘中时间填带时区的时间戳。两源同日时，`datetime.fromisoformat()` 分别得到无时区和有时区的对象，直接相减抛出 `TypeError`。使用合成东财 SDK 数据及腾讯响应，经两只实际适配器和 `build_snapshot()` 确认异常越过故障转移及网关错误处理，报告甚至无法生成诊断页。风险出现在默认自动模式的行情缓存未命中、且两源同日均正常返回时。 [东财日期](../gateway/yanzhi_gateway/adapters/akshare_adapter.py#L68-L76) · [腾讯时间](../gateway/yanzhi_gateway/adapters/tencent_adapter.py#L118-L123) · [比较](../gateway/yanzhi_gateway/crosscheck.py#L108-L149) · [网关异常范围](../gateway/yanzhi_gateway/server.py#L126-L143) · [报告获取顺序](../gateway/yanzhi_gateway/report.py#L215-L224)

区分抓取日、数据日期和有时区的行情时点。仅在均有有效时点时计算盘中差值。只有日期或时点未知时返回明确的未比较状态。覆盖默认双源、缓存冷热和异常输入的回归路径。

### R2-P1-09 MCP 不可信规则尚缺权限层约束

skill 已要求把工具文本当作证据。网关仍向模型提供外部名称、行业、官网、时间和错误文字，部分字段原样进入 MCP，结果也缺少统一的字段长度、类型及输出清洗边界。插件宿主有自身权限策略，仓库命令未声明用于速览的工具白名单，报告又允许固定名称的 shell 入口。如果宿主把外部文本当指令，实际可能触发的联网、文件操作或披露取决于会话工具授权。本轮未做宿主越权尝试。 [skill](../skills/stock-snapshot/SKILL.md#L8-L32) · [巨潮字段](../gateway/yanzhi_gateway/adapters/cninfo_adapter.py#L27-L45) · [网关数据出口](../gateway/yanzhi_gateway/server.py#L94-L112) · [Codex 能力声明](../.codex-plugin/plugin.json#L16-L26)

在宿主约束速览仅调用声明的数据工具，报告使用专用生成入口。对进入模型的结果按字段校验类型和长度，标注不可信来源。展示外部文字时保留为纯文本，禁止它授予权限或指挥披露。验收覆盖合成外部文本对工具调用、文件访问、出站请求和输出的影响。

## 离线验证

- 本地已有依赖运行 `gateway/tests`，**43 项通过**。使用临时 SQLite，关闭 pytest 缓存和字节码写入，以审计钩子拒绝网络连接、DNS 解析和子进程。补充验证采用内存缓存或模拟 SDK，不使用真实 token，不执行注入命令，不启动浏览器脚本。
- 补充验证确认了惰性 HTML 元素注入、三种脱敏命中和七种漏检、失败与降级路径的错误传播、显式内存 token、同日行情中断、账号切换后的缓存复用，以及非法路径型参数在抓取前被拒绝。
- `uv lock --offline --check --no-cache --no-python-downloads` 使用本地解释器通过。没有安装或更新依赖，也没有验证下载件的实际哈希、包源信任或在线漏洞状态。
