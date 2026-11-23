"""Build a clean plugin tree for Claude Code / Codex installs.

The repository root contains research, reviews and reports; those must not be
copied into the installed plugin. This script copies only runtime files.
"""

from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dist" / "yanzhi"

FILES = ["plugin.json", "README.md", "LICENSE", ".mcp.json"]
DIRS = [".claude-plugin", ".codex-plugin", "skills", "commands", "gateway"]
IGNORE = shutil.ignore_patterns(
    ".venv",
    "__pycache__",
    "*.pyc",
    ".pytest_cache",
    "*.egg-info",
    ".yanzhi",
    "tests",
    "reviews",
)


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    for name in FILES:
        shutil.copy2(ROOT / name, OUT / name)
    for name in DIRS:
        shutil.copytree(ROOT / name, OUT / name, ignore=IGNORE)
    print(f"built: {OUT}")


if __name__ == "__main__":
    main()
