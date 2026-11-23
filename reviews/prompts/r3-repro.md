第三轮可复现复核。读 reviews/round2-repro.md，逐条判断 FIXED / PARTIAL / STILL BROKEN。只报仍有实际影响的 P0/P1。

重点复核：data_digest 对顺序/缓存冷热稳定、evidence 纳入核对范围/冲突值/次源时点且文档说明其非跨时稳定、失败入账、参数规范化（含 periods 与 canonical symbol）、缓存 upsert、stale 保留原抓取时间。实际跑两轮与反序验证，但不要联网。写入 reviews/round3-repro.md，stdout ≤15 行。10 分钟。
