# 财报解读第二轮提示词审查

**发现 5 项仍有实际影响的 P1，0 项 P0。** 首轮 6 项中，1 项 FIXED，5 项 PARTIAL。核对了首轮报告、当前 skill、命令、README 和 stock-snapshot 的 description。全程离线，使用本地 Markdown 解析器、证券解析器和 fixture 验证了边界与回包形态。模型输出风险基于静态审查。

## 首轮逐项确认

| 首轮 P1 | 判定 | 本轮依据 |
| --- | --- | --- |
| 1. 不可信文本可冒充报告内容或指令 | PARTIAL | 工具文本已有转义规则，命令明确忽略代码以外的参数，原始参数仍能结束内联代码段并变成独立的 Markdown 块。 |
| 2. 缺少精确前期或分母为零时仍填派生值 | PARTIAL | 固定期间映射和零分母兜底已写明。计算前仍缺少精确指标口径检查，替代字段可以占据原指标的单元格并参与运算。 |
| 3. ROE 同比同时收到百分比和百分点指令 | PARTIAL | 正常基数下，ROE 已明确用百分点。上年同期为负时，覆盖所有指标的规则仍要求输出归母净利润的亏损话术和亿元单位。 |
| 4. 模板无法逐项追溯数字与公式操作数 | PARTIAL | 已要求直接值带来源期间和字段，派生值带公式和操作数。模板仍允许用报告级来源代替对实际字段路径及操作数的引用。 |
| 5. 命令遗漏读取证据摘要 | FIXED | 命令第 15 行和 skill 第 39 行均要求在取数后读取本次 `get_run_manifest`，skill 还规定失败时写「未获取」。 |
| 6. 缺少完整交易所标识解析与取数校验 | PARTIAL | 已列受支持写法，并要求保留显式市场和核对三份结果。复合标识的边界及请求与回包的比较方式仍未定义。 |

## 仍有实际影响的 P1

### 1. 原始命令参数可进入提示词的正文结构

命令在单反引号内直接插入 `$ARGUMENTS`，可信解析规则在其后。用带反引号和空行的参数做本地替换，Markdown 解析器将参数内的二级标题识别为独立标题。代码之外的文本因此可以伪装成命令正文，削弱提示词设定的输入边界。应由宿主做结构化传参或可靠编码，让模型只从参数字段读取证券标识。 [`commands/earnings.md:6–8`](../commands/earnings.md#L6)

### 2. 替代财务口径可填进固定行并被计算

执行流程只核对回包身份及状态，同比表固定展示加权 ROE 和基本 EPS。Tushare 的 ROE 字段是 `roe_unverified`，新浪兜底可返回 `roe_simple` 或 `eps_diluted`。这些字段有两期数值时可以算出变化，但写入固定行就会误报加权 ROE 或基本 EPS。应按 `data.indicators` 中的精确指标 ID、定义、单位和报告期绑定操作数。目标口径缺失时填缺失原因，替代口径按其自身标签展示。 [执行流程](../skills/earnings-review/SKILL.md#L38) · [同比表](../skills/earnings-review/SKILL.md#L56) · [Tushare 字段](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L196) · [新浪字段](../gateway/yanzhi_gateway/adapters/sina_adapter.py#L37)

### 3. 负基数规则把利润的亿元话术套给 EPS 和 ROE

硬规则同时要求负基数写「亏损收窄 X 亿元」等结论、EPS 写相对变化、ROE 写百分点。比如 EPS 从 −0.40 元/股变为 −0.20 元/股，相对公式会得到 −50%，而亿元话术也不适用。ROE 从 −8% 到 −6% 只有 +2 个百分点的变化，单凭两个 ROE 值无法得出亏损收窄金额。应将亏损话术限于归母净利润，负基数 EPS 保留两期值并用元/股描述变化，ROE 在两期值齐全时统一做百分点差。 [`SKILL.md:20–21`](../skills/earnings-review/SKILL.md#L20)

### 4. 报告仍无法把部分数字追到实际数据字段和端点

流程要求标注期间、字段、公式和操作数，但表格和窄屏示例没有引用位置，报告首部只留一个 `<source>`。例如 Tushare 财报合并 `income` 的收入和归母净利润与 `fina_indicator` 的比率，回包的总端点写作 `fina_indicator(+income)`。只看到报告级来源、期间和指标中文名，读者无法定位归母净利率的两个源字段，摘要也不能提供该映射。应在表格和窄屏格式使用可复用的引文，绑定工具、上游来源及端点、证券、期间、指标 ID 和 `source_column`。派生值引用各操作数及其单位，并给出公式。 [执行流程](../skills/earnings-review/SKILL.md#L40) · [报告模板](../skills/earnings-review/SKILL.md#L42) · [窄屏示例](../skills/earnings-review/SKILL.md#L102) · [Tushare 端点](../gateway/yanzhi_gateway/adapters/tushare_adapter.py#L210)

### 5. 复合标识可能被降成裸码，有效回包也可能被误判

命令未规定遇到无法整体匹配的市场标识时应停止提取。离线验证中，网关拒绝 `SH.000001` 和 `000001.SS`，却把其中的裸码 `000001` 解析为 `000001.SZ`。如果命令只提取数字，用户带沪市标识的请求会变成另一只证券。fixture 接收 `600519.SH` 后三项都返回裸码 `600519`，若按字符串比较就会错误报警。应先匹配完整标识，无法整体匹配时请用户澄清。三个查询使用同一个带市场的规范化标识，回包按其实际格式核对代码、可用的市场和 `provenance.fields.identity_verified`。`provenance.symbol` 来自请求，不能作为独立的回包身份凭据。 [命令解析](../commands/earnings.md#L8) · [身份检查](../skills/earnings-review/SKILL.md#L38) · [网关解析](../gateway/yanzhi_gateway/utils.py#L33) · [来源字段构造](../gateway/yanzhi_gateway/server.py#L136)
