第七轮定点确认（data）。只验证一件事：显式 sina 身份未验证的财报，在写入后热缓存、过期回退、直连首次请求三条路径上是否都强制 degraded 并带「无法验证证券身份」提示。读 reviews/round6-data.md 与 server.py 读取路径，跑一次 pytest。回答「还有 P0 吗」。写入 reviews/round7-data.md，stdout ≤5 行。不联网。
