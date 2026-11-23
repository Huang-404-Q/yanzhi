第三轮对抗复核。读 reviews/round2-adversarial.md，逐条判断 FIXED / PARTIAL / STILL BROKEN。只报仍有实际影响的 P0/P1。

重点复核：错误证券/指数/停牌、回包身份校验（腾讯/新浪/东财/巨潮/tushare）、时间未知不再显示“已核对”、腾讯坏时间不再回填当天、缓存旧值覆盖、缓存结构校验、同名源配置、负价/高低倒置、体积限制、报告注入。不要联网。写入 reviews/round3-adversarial.md，stdout ≤15 行。10 分钟。
