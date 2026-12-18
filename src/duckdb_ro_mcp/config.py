from __future__ import annotations

import math
import os
import re
from dataclasses import dataclass
from pathlib import Path

DEFAULT_MAX_ROWS = 1000
DEFAULT_MEMORY_LIMIT = "512MB"
DEFAULT_QUERY_TIMEOUT = 30.0

_MEMORY_LIMIT_RE = re.compile(
    r"^(?:[1-9]\d*(?:\.\d+)?|0\.\d*[1-9]\d*)"
    r"\s*(?:B|KB|MB|GB|TB|PB|KIB|MIB|GIB|TIB|PIB|%)\s*$",
    re.IGNORECASE,
)


def validate_memory_limit(value: str) -> str:
    """Validate and normalize a DuckDB memory limit string."""
    if not isinstance(value, str):
        raise ValueError(
            f"memory_limit must be a string, got {type(value).__name__}"
        )
    normalized = value.strip()
    if not _MEMORY_LIMIT_RE.fullmatch(normalized):
        raise ValueError(
            "memory_limit must be a valid positive DuckDB memory size, "
            f"got {value!r}"
        )
    return normalized


def validate_query_timeout(value: float) -> float:
    """Validate that query_timeout is a positive finite number of seconds."""
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or value <= 0
    ):
        raise ValueError(
            f"query_timeout must be a positive finite number, got {value!r}"
        )
    return float(value)


@dataclass(frozen=True, slots=True)
class ServerConfig:
    """Immutable server configuration."""

    duckdb_path: Path
    max_rows: int = DEFAULT_MAX_ROWS
    memory_limit: str = DEFAULT_MEMORY_LIMIT
    query_timeout: float = DEFAULT_QUERY_TIMEOUT

    def __post_init__(self) -> None:
        if (
            isinstance(self.max_rows, bool)
            or not isinstance(self.max_rows, int)
            or self.max_rows <= 0
        ):
            raise ValueError(
                f"max_rows must be a positive integer, got {self.max_rows!r}"
            )
        validate_memory_limit(self.memory_limit)
        validate_query_timeout(self.query_timeout)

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

        memory_limit = DEFAULT_MEMORY_LIMIT
        memory_limit_str = os.environ.get("DUCKDB_MEMORY_LIMIT", "")
        if memory_limit_str:
            try:
                memory_limit = validate_memory_limit(memory_limit_str)
            except ValueError as err:
                raise ValueError(
                    "DUCKDB_MEMORY_LIMIT must be a valid positive DuckDB memory "
                    f"size, got {memory_limit_str!r}"
                ) from err

        query_timeout = DEFAULT_QUERY_TIMEOUT
        query_timeout_str = os.environ.get("DUCKDB_QUERY_TIMEOUT", "")
        if query_timeout_str:
            try:
                parsed_timeout = float(query_timeout_str)
                query_timeout = validate_query_timeout(parsed_timeout)
            except ValueError as err:
                raise ValueError(
                    "DUCKDB_QUERY_TIMEOUT must be a positive number, "
                    f"got {query_timeout_str!r}"
                ) from err

        return cls(
            duckdb_path=db_path,
            max_rows=max_rows,
            memory_limit=memory_limit,
            query_timeout=query_timeout,
        )
