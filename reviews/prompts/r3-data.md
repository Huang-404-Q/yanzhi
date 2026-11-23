第三轮金融数据复核。读 reviews/round2-data.md（若不存在则读 round1-data.md），逐条判断 FIXED / PARTIAL / STILL BROKEN。只报仍有实际影响的 P0/P1。

重点复核：财报主源确为东财 F10、副源为新浪，且供应商标签不同；回包身份逐行校验；canonical 指标 definition 完全一致才比较；新浪回退口径使用独立 ID 与标签（摊薄 EPS 不再叫基本 EPS）；期间去重/排序/累计标注；成交量统一为股；停牌/负价/高低倒置拒绝；时点未知不算“已核对”。不要运行联网探测。写入 reviews/round3-data.md，stdout ≤15 行。10 分钟。
