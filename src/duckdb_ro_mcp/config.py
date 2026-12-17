from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_MAX_ROWS = 1000


@dataclass(frozen=True, slots=True)
class ServerConfig:
    """Immutable server configuration."""

    duckdb_path: Path
    max_rows: int = DEFAULT_MAX_ROWS

    @classmethod
    def from_env(cls) -> ServerConfig:
        path_str = os.environ.get("DUCKDB_PATH", "")
        if not path_str.strip():
            raise ValueError("DUCKDB_PATH must be a non-empty string")

        db_path = Path(path_str)

        max_rows = DEFAULT_MAX_ROWS
        max_rows_str = os.environ.get("DUCKDB_MAX_ROWS", "")
        if max_rows_str:
            try:
                max_rows = int(max_rows_str)
            except ValueError as err:
                raise ValueError(
                    f"DUCKDB_MAX_ROWS must be a positive integer, got {max_rows_str!r}"
                ) from err
            if max_rows <= 0:
                raise ValueError(
                    f"DUCKDB_MAX_ROWS must be a positive integer, got {max_rows_str!r}"
                )

        return cls(duckdb_path=db_path, max_rows=max_rows)
