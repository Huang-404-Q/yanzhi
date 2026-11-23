你是独立代码审查者，审查一个 Claude Code / Codex 金融插件 POC。仓库根目录就是当前工作目录。只读审查：唯一允许写的文件是 reviews/round1-eng.md，禁止修改任何源码、测试、配置。

要求：
1. 运行测试：cd gateway && PYTHONPATH=. ../.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider（不要安装依赖，不要联网）。
2. 通读 gateway/yanzhi_gateway/ 全部代码、tests/、README.md、金融助手插件-调研与规划-v1.md。
3. 找真实 bug 与夸大声明，重点：缓存键与 TTL、故障转移、交叉校验容差、单位换算（手→股、万元→元、亿元→元）、日期/as_of、NaN/None、SQLite 并发、异常吞掉、MCP 工具签名、report.py 的 HTML 生成与 CLI、manifest digest 的"可复现"是否跨进程/跨缓存状态成立。
4. 核对 README 中每一条"已验证/已实现"，给出证据或反证。
5. 只报告你能用代码或测试证明的问题；不确定的标注"疑似"。

输出：把完整清单写入 reviews/round1-eng.md，按 P0（阻断）/P1（应修）/P2（建议）排序，每条含 文件:行号、问题、为什么、建议修法。最后在 stdout 输出不超过 25 行的摘要（只列 P0/P1）。不要扩大范围，15 分钟内结束。
