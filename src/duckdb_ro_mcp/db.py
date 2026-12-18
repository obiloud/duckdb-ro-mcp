from __future__ import annotations

import re
import threading
from pathlib import Path
from typing import Any

import duckdb

from duckdb_ro_mcp.config import ServerConfig
from duckdb_ro_mcp.exceptions import (
    DatabaseNotFoundError,
    QueryExecutionError,
    ReadOnlyViolationError,
)

_WRITE_STATEMENTS = (
    "INSERT",
    "UPDATE",
    "DELETE",
    "DROP",
    "CREATE",
    "ALTER",
    "COPY",
    "ATTACH",
    "DETACH",
    "INSTALL",
    "LOAD",
    "EXPORT",
    "IMPORT",
    "CALL",
)

_PRAGMA_MUTATIONS = (
    "ENABLE_WRITE",
    "WRITE",
    "LOAD_EXTENSION",
    "INSTALL_EXTENSION",
    "SET ENABLE_WRITE",
    "SET WRITE",
    "ENABLE_LAZY_TRANSACTIONS",
)


def ensure_database_exists(duckdb_path: Path) -> None:
    """Verify the target DuckDB database file exists."""
    if not duckdb_path.is_file():
        raise DatabaseNotFoundError(f"Database file not found: {duckdb_path}")


def _validate_sql(sql: str) -> None:
    """Validate SQL query for read-only compliance.

    Args:
        sql: The SQL query to validate.

    Raises:
        QueryExecutionError: If the SQL is empty or has invalid syntax.
        ReadOnlyViolationError: If the SQL contains write/mutating operations.
    """
    # Reject empty SQL
    sql = sql.strip()
    if not sql:
        raise QueryExecutionError("Empty SQL query")

    # Strip comments for multi-statement detection
    cleaned_sql = re.sub(r"--.*?$", "", sql, flags=re.MULTILINE)
    cleaned_sql = re.sub(r"/\*.*?\*/", "", cleaned_sql, flags=re.DOTALL)

    # Reject multi-statement queries
    if ";" in cleaned_sql:
        raise ReadOnlyViolationError("Multi-statement queries are not allowed")

    # Check for write/DDL/admin/mutating statements
    sql_upper = sql.upper()
    for stmt in _WRITE_STATEMENTS:
        if re.search(rf"\b{stmt}\b", sql_upper):
            raise ReadOnlyViolationError(f"Write operation not allowed: {stmt}")

    # Check for mutating PRAGMA statements
    for pragma in _PRAGMA_MUTATIONS:
        if re.search(rf"\b{pragma}\b", sql_upper):
            raise ReadOnlyViolationError(f"Mutating PRAGMA not allowed: {pragma}")


def execute_read_query(
    config: ServerConfig, sql: str, params: list[Any] | tuple[Any, ...] | None = None
) -> dict[str, Any]:
    """Execute a read-only query against the DuckDB database.

    Args:
        config: Server configuration with database path, max_rows,
            memory_limit, and query_timeout settings.
        sql: The SQL query to execute.
        params: Optional parameters for parameterized queries.

    Returns:
        Dictionary with 'columns', 'rows', and 'truncated' fields.

    Raises:
        DatabaseNotFoundError: If the database file does not exist.
        ReadOnlyViolationError: If a write/DDL/admin/mutating statement is detected.
        QueryExecutionError: If the query fails to execute or times out.
    """
    ensure_database_exists(config.duckdb_path)

    sql = sql.strip()
    _validate_sql(sql)

    try:
        con = duckdb.connect(
            str(config.duckdb_path),
            read_only=True,
            config={"memory_limit": config.memory_limit.strip()},
        )
    except Exception as e:
        raise QueryExecutionError(f"Failed to connect to database: {e}") from e

    timed_out = threading.Event()
    done_lock = threading.Lock()
    finished = False

    def _interrupt_query() -> None:
        with done_lock:
            if finished:
                return
            timed_out.set()
            con.interrupt()

    timer = threading.Timer(config.query_timeout, _interrupt_query)
    timer.daemon = True
    timer.start()

    try:
        # Fetch up to max_rows + 1 to detect truncation accurately
        fetch_limit = config.max_rows + 1
        cursor = con.execute(sql, params) if params is not None else con.execute(sql)
        result = cursor.fetchmany(fetch_limit)

        truncated = len(result) > config.max_rows
        if truncated:
            result = result[: config.max_rows]

        columns = [col[0] for col in con.description or []]

        return {
            "columns": columns,
            "rows": result,
            "truncated": truncated,
        }

    except duckdb.InterruptException as e:
        if timed_out.is_set():
            raise QueryExecutionError(
                f"Query timed out after {config.query_timeout} seconds"
            ) from e
        raise QueryExecutionError(f"Query execution interrupted: {e}") from e
    except duckdb.Error as e:
        if timed_out.is_set():
            raise QueryExecutionError(
                f"Query timed out after {config.query_timeout} seconds"
            ) from e
        raise QueryExecutionError(f"Query execution failed: {e}") from e
    finally:
        # Lock ensures con.interrupt() cannot run against a closed connection.
        with done_lock:
            finished = True
        timer.cancel()
        con.close()
