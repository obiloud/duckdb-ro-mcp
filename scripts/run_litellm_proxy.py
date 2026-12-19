#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "litellm[proxy]>=1.83.9",
#   "python-dotenv>=1.0.0",
# ]
# [tool.uv]
# exclude-newer = "7 days"
# ///

from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv


def _load_env_files(repo_root: Path) -> None:
    # Load repo .env first, then optional local override
    # without clobbering explicit shell vars.
    for candidate in (repo_root / ".env", repo_root / ".env.local"):
        if candidate.is_file():
            load_dotenv(candidate, override=False)


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    _load_env_files(repo_root)

    if not os.environ.get("LITELLM_MASTER_KEY"):
        print(
            "Missing LITELLM_MASTER_KEY in environment or .env.",
            file=sys.stderr,
        )
        return 1

    config_path = repo_root / "litellm_config.yaml"
    if not config_path.is_file():
        print(f"Missing config file: {config_path}", file=sys.stderr)
        return 1

    host = os.environ.get("LITELLM_HOST", "127.0.0.1")
    port = os.environ.get("LITELLM_PORT", "4000")

    args = [
        "litellm",
        "--config",
        str(config_path),
        "--host",
        host,
        "--port",
        port,
    ]
    os.execvp("litellm", args)


if __name__ == "__main__":
    raise SystemExit(main())
