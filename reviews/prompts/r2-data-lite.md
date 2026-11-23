第二轮金融数据审查（轻量版）。不要运行任何联网探测，不要写自定义脚本拦截 socket，不要 monkeypatch 网络；只看代码、tests、fixtures，最多运行一次 pytest。

先读 reviews/round1-data.md，逐条判断当前代码是否修复（FIXED/PARTIAL/NOT FIXED）。

重点核对：
1. utils.resolve_symbol 是否保留显式交易所、拒绝 B 股/指数错配；适配器是否校验回包代码与市场。
2. akshare_adapter 的财报是否已改用 stock_financial_analysis_indicator_em（东财 F10），而不是 stock_financial_abstract（新浪）；新浪侧是否用 stock_financial_analysis_indicator。
3. crosscheck.FIN_INDICATORS/FIN_COMPARABLE：是否只比较同 canonical id 且 definition 相同的指标；skipped 是否记录口径差异。
4. 报告期去重、排序、累计口径标注；停牌/0 价处理。
5. 行情 time_mismatch 与同日不同时点的处理。

输出写入 reviews/round2-data.md，按 P0/P1/P2 排序；stdout ≤20 行。10 分钟内结束。
