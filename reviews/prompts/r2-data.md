第二轮金融数据审查。先读 reviews/round1-data.md，逐条核对是否修复（FIXED/PARTIAL/NOT FIXED）。再找剩余 P0/P1。

重点验证：resolve_symbol 是否保留交易所并拒绝 B 股/指数错配；腾讯/新浪/巨潮是否校验回包身份；财报是否真的改为 Eastmoney F10（stock_financial_analysis_indicator_em）与新浪指标，而不是两个新浪接口；canonical 指标与 definition 是否只比较同口径；期间去重/排序/累计口径；行情 time_mismatch 逻辑。只写 reviews/round2-data.md。stdout ≤25 行。15 分钟，不联网。
