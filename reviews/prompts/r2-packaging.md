第二轮插件打包审查。先读 reviews/round1-packaging.md，逐条核对是否修复（FIXED/PARTIAL/NOT FIXED）。再找剩余 P0/P1。

重点：plugin.json / .claude-plugin/* / .codex-plugin/* 是否符合规范；SKILL.md frontmatter；commands 的 $1 与引号；.mcp.json 是否只装 akshare、${CLAUDE_PLUGIN_ROOT} 在 Claude/Codex 的可解析性；uv.lock 与依赖下限；首次安装失败模式；README 安装步骤与实际命令一致性；Codex 是否诚实标为实验性。只写 reviews/round2-packaging.md。stdout ≤25 行。15 分钟，不联网。
