"""Register the YanZhi data gateway in Codex's config.toml.

Codex 0.170 loads MCP servers from config.toml, not from plugin manifests, so
plugin installation alone does not expose `yanzhi-data`. This script appends a
`[mcp_servers.yanzhi-data]` block pointing at the installed gateway.
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

DEFAULT_GATEWAY = Path(__file__).resolve().parents[1] / "dist" / "yanzhi" / "gateway"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--gateway", default=str(DEFAULT_GATEWAY))
    parser.add_argument(
        "--config", default=str(Path.home() / ".codex" / "config.toml")
    )
    args = parser.parse_args()

    gateway = Path(args.gateway).resolve()
    if not (gateway / "pyproject.toml").exists():
        print(f"error: not a gateway directory: {gateway}")
        return 2
    config = Path(args.config)
    text = config.read_text(encoding="utf-8") if config.exists() else ""
    if "[mcp_servers.yanzhi-data]" in text:
        print("already registered")
        return 0

    block = f'''
[mcp_servers.yanzhi-data]
command = "uv"
args = ["run", "--locked", "--project", "{gateway.as_posix()}", "--extra", "akshare", "yanzhi-gateway"]
env = {{ YANZHI_ADAPTER = "auto" }}
'''
    if config.exists():
        shutil.copy2(config, config.with_suffix(".toml.bak-yanzhi"))
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(text.rstrip() + "\n" + block, encoding="utf-8")
    print(f"registered yanzhi-data -> {gateway}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
