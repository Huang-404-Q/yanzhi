第二轮对抗审查。先读 reviews/round1-adversarial.md，逐条核对是否修复（FIXED/PARTIAL/NOT FIXED）。再找剩余 P0/P1。

重点构造失败场景：错误市场/别的证券回包、停牌 0 价、GBK 乱码、超大/畸形响应、时点相差数小时、缓存投毒（换源/换 periods）、stale 超龄、并发同键写、数据文本含指令、报告字符串注入、全失败诊断页。每条写"用户实际会看到什么"。只写 reviews/round2-adversarial.md。stdout ≤25 行。15 分钟，不联网。
