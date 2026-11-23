第三轮工程复核。读 reviews/round2-eng.md，逐条判断：FIXED / PARTIAL / STILL BROKEN，必须给出当前代码位置与证据。只报告仍有实际影响的 P0/P1，不要扩新范围。

重点复核：日期与带时区时间比较不崩、指数代码拒绝、缓存 upsert 不旧覆盖新、缓存读取结构校验、源指纹含 schema 与 token 作用域、失败入账、双摘要排序与 evidence 覆盖、CLI 异常退出码。运行一次 pytest（cd gateway && PYTHONPATH=. ../.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider）。写入 reviews/round3-eng.md，stdout ≤15 行。10 分钟，不联网。
