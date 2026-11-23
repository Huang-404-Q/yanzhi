你是独立可复现性审查者，审查一个宣称"同数据两次运行结果一致"的金融插件。仓库根目录即当前目录。只读：唯一允许写 reviews/round1-repro.md，禁止改源码。

重点：
1. 读 provenance.py、server.py、cache.py、report.py。核对 content_hash 与 manifest digest 的输入：是否只包含数据/来源/代码/as_of？跨进程、跨缓存冷热、跨工具调用顺序是否稳定？浮点、int/float、dict 顺序、NaN、时区会怎样？
2. 缓存键是否完整（kind、symbol、adapter、periods/variant、source）？换 adapter、换 periods、换源后是否可能读到错误缓存？stale fallback 是否会被误当成新鲜数据？
3. 复现摘要是否覆盖"分析结论"所需的全部输入？只覆盖数据是否足以声称"分析可复现"？报告 digest 与 MCP manifest 是否同一个东西？
4. 实际跑两轮验证：用 fixture 与真实源各跑一次（真实源失败可接受），比较 digest；再验证缓存命中前后 digest 一致。
5. 检查 README/规划文档中的复现声明是否超出实现。

输出 reviews/round1-repro.md，P0/P1/P2，每条含位置、复现步骤、结论、修法。stdout ≤25 行。15 分钟，不要联网。
