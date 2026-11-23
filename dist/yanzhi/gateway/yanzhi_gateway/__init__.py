"""YanZhi data gateway: one MCP server, every A-share number traceable."""

import os

# akshare prints tqdm progress bars to stderr; keep agent-facing output clean.
os.environ.setdefault("TQDM_DISABLE", "1")

__version__ = "0.1.0"
