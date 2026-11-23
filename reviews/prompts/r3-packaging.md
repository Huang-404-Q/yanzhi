第三轮打包复核。读 reviews/round2-packaging.md，逐条判断 FIXED / PARTIAL / STILL BROKEN。只报仍有实际影响的 P0/P1。

重点复核：.codex-plugin/plugin.json 是否绑定 mcpServers；Codex 变量 ${PLUGIN_ROOT} 与 Claude 变量是否分开；fixture 是否已进包；wheel 是否可含 fixture；命令 $ARGUMENTS 与引号；README 本地/远程安装命令是否可执行；uv.lock 与 extras；Codex 是否诚实标为实验性。不要实际安装。写入 reviews/round3-packaging.md，stdout ≤15 行。10 分钟，不联网。
