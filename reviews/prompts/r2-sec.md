第二轮安全与合规审查。先读 reviews/round1-sec.md，逐条核对是否修复（FIXED/PARTIAL/NOT FIXED）。再找剩余 P0/P1。

范围：report.py、server.py、adapters、commands、skills、.mcp.json、pyproject/uv.lock。重点：HTML 全字段转义、错误脱敏（token/URL/path）、命令参数注入、tushare token 处理（不再 set_token）、HTTP 传输风险是否披露、SSRF/重定向、MCP 文本不可信规则、依赖锁定、数据授权与分享边界。只写 reviews/round2-sec.md。stdout ≤25 行。15 分钟，不联网。
