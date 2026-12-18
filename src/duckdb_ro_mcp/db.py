from __future__ import annotations

import re
from typing import Any

import duckdb

from duckdb_ro_mcp.config import ServerConfig
from duckdb_ro_mcp.exceptions import (
    DatabaseNotFoundError,
    QueryExecutionError,
    ReadOnlyViolationError,
)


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
    if cleaned_sql.count(";") > 0:
        raise ReadOnlyViolationError("Multi-statement queries are not allowed")

    # Check for write/DDL/admin/mutating statements
    sql_upper = sql.upper()
    write_statements = [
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
    ]

    for stmt in write_statements:
        pattern = rf"\b{stmt}\b"
        if re.search(pattern, sql_upper):
            raise ReadOnlyViolationError(f"Write operation not allowed: {stmt}")

    # Check for mutating PRAGMA statements
    pragma_mutations = [
        "ENABLE_WRITE",
        "WRITE",
        "LOAD_EXTENSION",
        "INSTALL_EXTENSION",
        "SET ENABLE_WRITE",
        "SET WRITE",
        "ENABLE_LAZY_TRANSACTIONS",
    ]
    for pragma in pragma_mutations:
        if re.search(rf"\b{pragma}\b", sql_upper):
            raise ReadOnlyViolationError(f"Mutating PRAGMA not allowed: {pragma}")


def execute_read_query(
    config: ServerConfig, sql: str, params: list[Any] | tuple[Any, ...] | None = None
) -> list[tuple[Any, ...]]:
    """Execute a read-only query against the DuckDB database.

    Args:
        config: Server configuration with database path and max_rows limit.
        sql: The SQL query to execute.
        params: Optional parameters for parameterized queries.

    Returns:
        List of rows as tuples.

    Raises:
        DatabaseNotFoundError: If the database file does not exist.
        ReadOnlyViolationError: If a write/DDL/admin/mutating statement is detected.
        QueryExecutionError: If the query fails to execute.
    """
    # Check if database file exists
    if not config.duckdb_path.is_file():
        raise DatabaseNotFoundError(f"Database file not found: {config.duckdb_path}")

    # Reject empty SQL
    sql = sql.strip()
    if not sql:
        raise QueryExecutionError("Empty SQL query")

    # Reject multi-statement queries
    if ";" in sql:
        raise ReadOnlyViolationError("Multi-statement queries are not allowed")

    # Validate SQL before execution
    _validate_sql(sql)

    # Open read-only connection
    try:
        con = duckdb.connect(str(config.duckdb_path), read_only=True)
    except Exception as e:
        raise QueryExecutionError(f"Failed to connect to database: {e}") from e

    try:
        # Execute query with parameters if provided
        if params is not None:
            result = con.execute(sql, params).fetchall()
        else:
            result = con.execute(sql).fetchall()

        # Enforce max_rows limit
        max_rows = config.max_rows
        if len(result) > max_rows:
            result = result[:max_rows]

        return result

    except duckdb.Error as e:
        raise QueryExecutionError(f"Query execution failed: {e}") from e
    finally:
        con.close()
