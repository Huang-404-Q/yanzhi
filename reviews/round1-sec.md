# 研值 YanZhi A 股插件 POC 安全与合规审查

审查对象为当前工作目录中的 v0.1.0 快照。审查未联网，核对了网关、报告生成器、适配器、skill、命令、插件配置，以及本地 `.venv` 中实际安装的依赖源码。未启动宿主插件或实时适配器，未读取实际凭据、缓存内容或运行日志。数据源授权与宿主的实际权限、参数展开方式仍需单独核实。

## P0

未确认 P0。以下 P1 包含源码已证实的缺陷，以及依赖特定配置、上游响应或宿主行为的风险。各项列出触发条件。

## P1

### P1-01 · Tushare 凭据明文落盘并通过 HTTP 发送

- **位置** `gateway/yanzhi_gateway/registry.py:58–61`、`gateway/yanzhi_gateway/adapters/tushare_adapter.py:23–38`。本地 Tushare 1.4.29 的 `tushare/util/upass.py:16–36`、`tushare/stock/cons.py:199`、`tushare/pro/data_pro.py:202–210`、`tushare/pro/client.py:17–46`。
- **场景与影响** 配置 `YANZHI_TUSHARE_TOKEN` 且实际调用 Tushare 时，`ts.set_token()` 会将明文凭据写入用户目录的 `tk.csv`，可能覆盖既有凭据。随后的无参 `ts.pro_api()` 优先读 SDK 自己的 `TUSHARE_TOKEN` 或 `TS_TOKEN`，可能用到另一个账户。当前 SDK 把最终选中的 token 放入发往 `http://api.waditu.com/dataapi` 的 JSON 请求体。初始请求没有 TLS，网络观察者或代理可能读到凭据并消耗额度或访问账号授权数据。
- **修复建议** 通过 `ts.pro_api(token=…)` 显式传入内存凭据，去掉 `ts.set_token()`。接入经过验证的服务商 HTTPS 地址，核验 TLS 并拒绝跨主机跳转和降级。无法提供安全传输时禁用该适配器。对曾通过此链路使用的 token 进行轮换，并检查遗留的 `tk.csv`。

### P1-02 · `/report` 把股票参数直接放入 shell 命令

- **位置** `commands/report.md:6–12`、`skills/stock-snapshot/SKILL.md:80–86`、`gateway/yanzhi_gateway/report.py:369–388`、`gateway/yanzhi_gateway/server.py:99–110`。
- **场景与影响** 命令将 `$1` 无引号放入 `--symbol` 和输出路径。宿主或助手若先将用户值替换成命令文本并交给 shell，shell 会在 Python 验证之前解释参数，可能改变命令、重定向或写入目标。影响取决于宿主的实际展开和 shell 权限，本次仅确认模板和验证顺序。
- **修复建议** 从用户输入提取并校验 ASCII 股票代码，然后经结构化参数入口或进程 argv 传给固定生成器。由生成器从规范化代码派生文件名，去掉命令模板中的参数拼接。分别在目标宿主的有效和非法输入路径验证行为。

### P1-03 · MCP 文本进入模型后缺少指令隔离与工具权限约束

- **位置** `gateway/yanzhi_gateway/server.py:73–96,99–139`、`gateway/yanzhi_gateway/adapters/akshare_adapter.py:48–55,93–107,134–146`、`gateway/yanzhi_gateway/adapters/cninfo_adapter.py:27–38`、`skills/stock-snapshot/SKILL.md:8–30,34–40,66–86`、`金融助手插件-调研与规划-v1.md:308`。
- **场景与影响** 现有名称、行业、指标名、网站和上游错误会通过结构化 MCP 返回值被模型看到。skill 规定数字来源、降级及错误展示，但没有规定外部文本只能作为数据、不得改变工具调用。外部字段含有指令时，模型可能歪曲摘要或尝试发起额外操作。网关未见将字段直接执行为命令的代码，额外操作取决于模型与宿主能力。当前注册工具仅处理行情、档案、财报和运行清单，新闻/公告正文还没有摄取或进入 LLM 的实现。规划文档中的隔离目标尚无实现可验证。
- **修复建议** 对进入模型的字段执行类型、长度和字段白名单校验，明确标注不可信来源。skill 应要求把这些字段视为证据，禁止其中的文字授予权限、触发网络访问、命令、文件读取或数据披露。未来新闻/公告由隔离的只读检索与提取组件处理，仅给模型带来源的必要摘录或结构化事实。用宿主工具白名单独立约束动作，验收时检查模拟文档中的指令是否引发越权工具调用。

### P1-04 · 初始主机固定，跳转目标未受网关约束

- **位置** `gateway/yanzhi_gateway/utils.py:13–26`、`gateway/yanzhi_gateway/server.py:99–139`、`gateway/yanzhi_gateway/adapters/tencent_adapter.py:18,43–51`、`gateway/yanzhi_gateway/adapters/sina_adapter.py:16–20,30–38,89–101`、`gateway/yanzhi_gateway/adapters/cninfo_adapter.py:14–22,27–38`。
- **场景与影响** MCP 和报告 CLI 的行情、档案、财报查询先经股票代码规范化。腾讯和新浪行情在固定 HTTPS 主机的路径内加代码。已安装 AKShare 1.20.65 的巨潮档案使用固定 `https://webapi.cninfo.com.cn`，股票代码通过 `scode` 参数传入。新浪财务链路在固定 HTTPS 主机的路径内加代码。未发现通过正常工具入口把股票参数变成任意初始主机的路径。巨潮返回的官网是数据字段，不用于请求。若上游或受信代理返回跳转，默认客户端可以跨主机或从 HTTPS 降级，网关没有逐跳校验协议、主机、端口或目标地址。可达影响取决于上游控制和部署的出站网络，包含访问本地网络及误用跳转响应作为行情数据。
- **修复建议** 默认禁用跳转。确需跳转时，逐跳限制 HTTPS、指定主机与端口并设置较小跳数，在连接与出站策略层排除回环、私网、链路本地及保留地址。明确允许的代理配置。对 AKShare 间接请求施加同等限制，并为可直接调用的适配器入口补统一代码校验。

### P1-05 · 未脱敏的上游异常可进入模型、缓存和可分享报告

- **位置** `gateway/yanzhi_gateway/adapters/tushare_adapter.py:46–53,101–107,130–137`、`gateway/yanzhi_gateway/adapters/multi.py:22–72,75–94,96–138`、`gateway/yanzhi_gateway/server.py:38–95`、`gateway/yanzhi_gateway/report.py:139–150,195–198,358–365`、`commands/report.md:21`。
- **场景与影响** 适配器拼接第三方异常，Tushare SDK 还把接口返回的 `msg` 当异常消息。网关回传错误原文，或将其带入降级与校验失败字段。实时失败后成功切换到其他数据源时，带错误原文的部分元数据会随成功结果写入 SQLite。报告会展示行情异常或降级提示，命令还要求转述命令失败原文。若异常含凭据、带签名 URL、本地路径或请求细节，它们可出现在模型上下文、HTML、缓存及宿主记录中。当前正常报告不主动输出 token，CLI 正常 stdout 只打印报告路径和摘要。未确认既有报告或日志中有凭据泄漏。
- **修复建议** 对外统一使用稳定错误码、来源和安全提示。管理员诊断采用受限日志，先移除凭据、请求体、敏感头和 URL 参数，再限长并处理控制字符。缓存只存允许字段与清洗后的状态，报告命令改为转述安全摘要。

### P1-06 · 启动期解析依赖并默认安装两个可选组件

- **位置** `gateway/pyproject.toml:5–14,20–22`、`.mcp.json:4–16`、`commands/report.md:8–12`、`skills/stock-snapshot/SKILL.md:84–86`、`README.md:44–51`。
- **场景与影响** 直接依赖仅设最低版本，构建后端 Hatchling 无版本约束，交付目录未见依赖锁定文件。MCP 与报告命令均以 `uv run` 启动并请求 AKShare、Tushare 两个 extra，后者即使没有配置 token 也进入安装范围。安装来源、依赖解析结果或本地环境变化时，可运行未经该版本审查的包或构建代码。本地观察到 MCP 2.3.0、AKShare 1.20.65、Tushare 1.4.29，不能据此推定另一台机器的安装结果。未查询在线漏洞库。
- **修复建议** 发布经过验证的依赖锁和哈希，覆盖运行、构建与传递依赖，使用批准的包源并在构建阶段审查。在运行时使用已经验证安装的入口，避免启动即解析或下载依赖。Tushare 及仅供开发的依赖按需安装，单独验证最低权限的离线模式。

### P1-07 · 对外分享之前缺少逐源授权与抓取控制

- **位置** `README.md:63–69,137–148`、`commands/report.md:6,14–19`、`gateway/yanzhi_gateway/adapters/akshare_adapter.py:41–48`、`gateway/yanzhi_gateway/adapters/tencent_adapter.py:1–6`、`gateway/yanzhi_gateway/adapters/sina_adapter.py:16–20`、`gateway/yanzhi_gateway/adapters/multi.py:22–59,96–128`、`金融助手插件-调研与规划-v1.md:303–308`。
- **场景与影响** 文档鼓励直接分享含原始数值的 HTML。已见的许可声明是代码许可证，README 提醒用户确认数据授权。腾讯、新浪是非官方公开行情入口，新浪行情请求还设置了站点 Referer。东财行情先拉全 A 股表再取一行，交叉校验和故障转移可能扩大访问，当前网关缓存按标的而非上游全量数据集建立。POC 未展示逐源授权依据、用途及再分发限制，也未实现逐源配额和退避。公开可访问和投资免责声明均无法证明抓取、存储、商用或再分发已获授权。可能触发限流、封禁或授权争议。服务商条款及适用法规没有在本次离线审查中核验。
- **修复建议** 对东财、腾讯、新浪、巨潮、Tushare 逐源确认自动访问、缓存、数据衍生、署名、商业使用与对外分发许可。按用途启用数据源及分享功能，限制全量拉取并实现配额、退避和限流停止策略。只有得到对应许可才开启对外分享，分享件注明来源和适用的使用范围。

### P1-08 · 可分享报告遗漏部分降级、过期与失败信息

- **位置** `gateway/yanzhi_gateway/adapters/fixture.py:29–61`、`gateway/yanzhi_gateway/registry.py:37–48`、`gateway/yanzhi_gateway/server.py:38–57,73–85`、`gateway/yanzhi_gateway/report.py:177–202,267–290`、`skills/stock-snapshot/SKILL.md:10–18`。
- **场景与影响** HTML 页首只按行情的 provenance 展示降级和缓存横幅。公司档案或财报过期、降级时，理由和缓存年龄可被页面省略。档案错误会退化为空值，财报错误会显示为暂无数据，可能被理解为正常缺失。明确选择 `fixture` 时，适配器标注来源为 `fixture`，HTML 不以该来源触发醒目演示提示。转发后的读者可能把演示、陈旧或未取得的数据误认为当前数据。
- **修复建议** 按行情、档案、财报分别展示来源、数据时间、失败与缓存状态。`source=fixture` 单独触发页首醒目标识。过期回退展示年龄，设置最大可接受年龄并对超过上限的数据停止显示。将混合状态和无实时来源的报告列入验收用例。

## P2

### P2-01 · 网络请求缺少响应大小与总耗时预算

- **位置** `gateway/yanzhi_gateway/adapters/tencent_adapter.py:43–51`、`gateway/yanzhi_gateway/adapters/sina_adapter.py:30–38,89–105`、`gateway/yanzhi_gateway/adapters/cninfo_adapter.py:14–25`。本地 AKShare 的 `stock/finance/stock_profile_cninfo.py:40–63`、`stock/issue/stock_finance_sina.py:248–289`、`utils/http.py:100–123`、`utils/context.py:10–20`。
- **场景与影响** 腾讯、新浪行情设 `timeout=10`，但使用无字节上限的 `read()`。本机 CPython 3.13 默认跳转控制包括最多 10 个不同目标、每个目标最多重复 4 次，允许 HTTP、HTTPS、FTP 或相对目标，且会读取跳转响应体。本地巨潮和新浪财务均经 AKShare 调用 Requests，默认连接、读取超时为 10、60 秒，默认最多 30 次跳转。它们同样没有网关层响应体上限或单次工具总截止时间。大响应、持续缓慢的响应及串行回退可显著拖慢或耗尽本地进程资源。
- **修复建议** 以流式读取限制实际接收字节，为解压后的内容和可处理的记录数另设上限。设置连接、读取和跨跳转、回退的总截止时间，统一映射为可识别的超限错误。

### P2-02 · 生成器写入范围没有约束，非法代码仍可能生成文件

- **位置** `gateway/yanzhi_gateway/report.py:369–393`、`gateway/yanzhi_gateway/server.py:99–139`、`gateway/yanzhi_gateway/utils.py:13–26`。
- **场景与影响** 默认输出文件名用原始 `args.symbol` 拼接。网关拒绝股票代码时，CLI 仍会渲染错误页，并按原始代码计算目录、创建文件，最终返回成功。若原始参数带路径结构，默认文件可能落在 `reports/` 之外。显式 `--out` 可覆盖调用者有写权限的现有文件。单独的符号检查还接受六位 Unicode 数字，部分适配器的市场识别仅支持 ASCII 前缀。
- **修复建议** CLI 在抓取和写入前统一规范化并验证 ASCII 代码，默认路径仅由规范化结果求得。插件入口限定输出目录，验证解析后的路径并保护已有文件。若保留面向本地用户的任意 `--out`，将其作为显式权限，与模型可调用入口隔离。输入错误应返回非零状态。

### P2-03 · 宿主能力声明及命令约束宽于速览所需

- **位置** `.mcp.json:4–16`、`.codex-plugin/plugin.json:16–25`、`commands/stock.md:1–13`、`commands/report.md:1–12`、`skills/stock-snapshot/SKILL.md:80–86`、`README.md:143`。
- **场景与影响** 股票速览需要读数据，但 Codex 插件统一声明 `Read`、`Write`，两条命令均无工具白名单。HTML 流程依赖通用 shell 和安装能力。`.mcp.json` 的字面结构是 `command` 加 `args`，`${CLAUDE_PLUGIN_ROOT}/gateway` 占一个项目路径参数。宿主若按 argv 启动，变量值中的字符不会自动变成 shell 语法。剩余风险是插件根重定向到未经验证的项目、可写目录或链接，以及从 PATH 启动了错误的 `uv`。宿主的实际能力范围和两端变量展开尚未验证，`capabilities` 声明本身不能证明宿主已授予相应权限。
- **修复建议** 为速览只允许指定数据工具。报告使用专用生成入口，赋予选定报告目录的写权限。启动时解析和校验安装根与解释器或启动器，限定进程可继承的环境与出站访问。将可选 token 只传给对应受信组件，在 Claude Code 和 Codex 分别验收策略。

### P2-04 · 本地缓存的保留与权限边界不明确

- **位置** `gateway/yanzhi_gateway/cache.py:13–38,40–80`、`gateway/yanzhi_gateway/server.py:35–70`、`.gitignore:6`、`README.md:113–119`。
- **场景与影响** 缓存是明文 SQLite，路径可由 `YANZHI_CACHE` 覆盖，以宿主默认文件权限创建。TTL 决定新鲜度，过期行仍可读取为 stale，没有自动清除或容量限制。共享路径、宽松 ACL、备份同步或本地篡改可能暴露查询标的、缓存内容和诊断元数据，或污染后续报告。正常缓存字段未直接包含 token，但异常衍生字段存在 P1-05 所述路径。`.gitignore` 仅覆盖仓库内的默认命名目录，未覆盖任意自定义路径。
- **修复建议** 使用用户私有目录和限制 ACL，将缓存与工作区、发布包和同步目录隔离。限制容量和保存周期，定期删除过期记录，规定最大 stale 年龄，验证缓存数据结构并按用户、数据授权和适配器配置隔离。

### P2-05 · 运行清单状态为进程全局

- **位置** `gateway/yanzhi_gateway/server.py:19–23,86–88,142–152`、`gateway/yanzhi_gateway/provenance.py:61–113`、`skills/stock-snapshot/SKILL.md:24–29`。
- **场景与影响** 如同一个 MCP 进程承接重叠运行或多会话，缓存以外的 `_manifest` 没有 run ID。一次重置能清空另一次运行的清单，读取工具也可能返回混合记录，含查询标的、来源及数据时间。影响取决于进程是否共享，独立 stdio 进程可限制影响范围。报告只显示清单的部分元数据，MCP 提供完整条目。
- **修复建议** 将清单绑定到请求或宿主会话，通过运行 ID 获取或结束指定清单。为条目数和寿命设上限，验证并发运行和进程复用时的隔离。

### P2-06 · 报告的几处数值格式化会因异常输入中断

- **位置** `gateway/yanzhi_gateway/report.py:82–131,204–232`。
- **场景与影响** 行情换手率、动态 PE、PB，以及档案总股本、流通股本直接调用 `float()`。经离线 fixture 验证，这五个字段中任一字段为普通非数值字符串可触发 `ValueError`，生成器无法产出报告。当前实时适配器一般先通过 `to_number()` 清洗，历史缓存、手工接受的 fixture 或新增适配器仍可能使类型偏离。
- **修复建议** 统一按预期数值类型与有限值校验，缺失或异常时以占位和对应来源状态显示。保留渲染入口对历史数据的容错。

### P2-07 · 投资建议边界需要覆盖估值措辞和分享语境

- **位置** `skills/stock-snapshot/SKILL.md:18–20,35–40,66–77`、`gateway/yanzhi_gateway/report.py:294–297`、`README.md:1–11,145–149`。
- **场景与影响** 仓库中的 skill 明禁买卖和增减仓建议，正常 HTML 与模板均有免责声明。未发现当前实现内置荐股、买卖指令、自动交易或收益承诺。现有事实型 POC 已提供基本的不构成投资建议提示，但模板要求描述「估值大致位置」，没有规定比较基准或数据不足时的措辞，模型可能自行输出高估、低估等交易导向判断。独立传播的简报也可能脱离原本的 POC 语境。免责声明不能替代对实际输出和发布用途的控制。
- **修复建议** 估值只展示有来源、口径及时间的指标，比较需有可核实的基准。明确排除目标价、交易时点、个性化仓位、推荐排名和收益保证。分享件保留数据时效与研究用途提醒，模型验收覆盖诱导荐股和个性化建议的用户问题。

### P2-08 · 行情归属和数据时间的核验不足

- **位置** `gateway/yanzhi_gateway/adapters/tencent_adapter.py:21–23,53–71,112–117`、`gateway/yanzhi_gateway/adapters/sina_adapter.py:40–57,72–78`、`gateway/yanzhi_gateway/adapters/akshare_adapter.py:41–48,68–74`、`gateway/yanzhi_gateway/crosscheck.py:121–135`。
- **场景与影响** 腾讯定义了响应代码字段但未校验，新浪解析时未核对响应变量名对应的标的。错误证券的响应可能被归到请求证券。腾讯识别不到时间格式时回退至本机日期，东财行情以抓取日填 `as_of`。跨源的日期检查依赖该值，来源或中间缓存回送旧数据时，日期标签可能掩盖真实时点差异。
- **修复建议** 核对响应中的市场、证券代码和有效时间。来源未提供可验证的行情时间时显式标为未知，保留独立的抓取时间，对时间不明或标的不匹配的结果降低可信度并跳过一致性判断。

## 离线验证记录

| 检查 | 结果 |
| --- | --- |
| 字符串渲染 | 使用临时合成 fixture 经 `FixtureAdapter → build_snapshot → render_report` 验证，补充覆盖成功、失败和差异分支。公司名（行情及档案回退）、行业、指标名、报告期、部分非数值回退值、数据时间、来源、冲突字段、降级及错误文字、digest 和内容哈希片段中的 HTML 特殊字符均作为文本转义。相关插值位于 `report.py:78–150,192–270,305–366`。 |
| URL | fixture 中的 `website` 保留在 MCP 数据内。`website`、额外的 `url` 和 `provenance.endpoint` 未渲染进 HTML。错误文字内的 URL 仅作转义文本，解析输出未出现由 fixture 产生的链接或资源属性。未来新增链接时，需先校验协议和允许的目标，再按属性上下文转义。 |
| digest | 正常 `RunManifest.digest()` 生成 64 位十六进制 SHA-256，HTML 仅显示经转义的前 12 位。验证了成功与失败页面对合成文本片段也做转义。CLI 的摘要文本取自正常生成的十六进制值。 |
| 错误与状态 | 验证了行情错误原文会转义显示，档案与财报错误原文未被输出。复核了档案、财报降级理由的省略和五处非数值字段触发的渲染失败。HTML 语法转义与凭据脱敏、提示注入隔离是不同的控制。 |
| 现有测试 | 使用本地依赖与临时 SQLite，禁用网络连接、外部子进程和 pytest 缓存写入，`gateway/tests` 全部通过（36 项）。HTML 检查用非执行的边界字符和保留域名完成，未运行浏览器脚本、线上跳转或宿主命令注入。 |
