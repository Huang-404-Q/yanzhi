第三轮安全复核。读 reviews/round2-sec.md，逐条判断 FIXED / PARTIAL / STILL BROKEN。只报仍有实际影响的 P0/P1。

重点复核：HTML 全字段转义（含校验 reason）、错误脱敏、命令参数不拼 shell、tushare 不再 set_token 且 HTTP 风险已披露、直连禁止重定向、依赖锁定、缓存读取校验、数据授权边界。不要执行网络探测。写入 reviews/round3-sec.md，stdout ≤15 行。10 分钟，不联网。
