你是独立产品审查者，站在"会用 Claude Code / Codex 的个人投资者"立场，审查一个 A 股金融插件 POC。仓库根目录就是当前工作目录。只读审查：唯一允许写的文件是 reviews/round1-product.md，禁止修改任何源码、报告或配置。

先读：README.md、金融助手插件-调研与规划-v1.md、skills/stock-snapshot/SKILL.md、commands/stock.md、commands/report.md、reports/600519-fixture.html、reports/600519-live.html。

审查重点：
1. 五个卖点（数字可溯源 / 结论可复现 / A股原生 / 跨端 / 低成本）逐条核对：报告与代码是否兑现？哪些只是口号？
2. 交叉校验状态对普通用户是否可理解？partial 会不会被误读？需要补什么文案？
3. provenance 是否真的能让人"点回出处"？现在缺少哪些字段级映射（例如 最新价 → 哪个接口的哪一列）？
4. 报告信息架构与视觉：中文红涨绿跌、数字对齐、移动端、可分享性、第一屏说服力。
5. Skill 的硬规则能否真正约束模型不编数字？找出话术漏洞。
6. 安装与首次使用是否清晰？Codex 端未验证是否诚实披露？
7. 找出"营销大于实现"的地方。

输出：完整问题清单写入 reviews/round1-product.md，按 P0/P1/P2 排序，每条含位置、问题、影响、建议。stdout 摘要不超过 25 行。15 分钟内结束，不要联网。
