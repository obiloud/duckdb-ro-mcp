from __future__ import annotations

import re
from typing import Any

import duckdb

from duckdb_ro_mcp.config import ServerConfig
from duckdb_ro_mcp.db import execute_read_query
from duckdb_ro_mcp.exceptions import (
    DatabaseNotFoundError,
    DuckDbMcpError,
    QueryExecutionError,
    ReadOnlyViolationError,
)


def create_server(config: ServerConfig) -> Server:
    """Create and return a read-only DuckDB MCP server.

    Args:
        config: Server configuration containing database path and max_rows limit.

    Returns:
        A configured Server instance.

    Raises:
        DatabaseNotFoundError: If the configured database file does not exist.
    """
    return Server(config)


class Server:
    """Read-only DuckDB MCP server."""

    def __init__(self, config: ServerConfig) -> None:
        """Initialize the server with a configuration.

        Args:
            config: Server configuration containing database path and max_rows limit.

        Raises:
            DatabaseNotFoundError: If the configured database file does not exist.
        """
        self.config = config
        db_path = config.duckdb_path
        if not db_path.exists():
            raise DatabaseNotFoundError(f"Database file not found: {db_path}")

        self._connection = duckdb.connect(str(db_path), read_only=True)

    def run_query(
        self,
        sql: str,
        params: list[Any] | tuple[Any, ...] | None = None,
    ) -> list[dict[str, Any]]:  # noqa: E501
        """Execute a read-only SQL query and return results.

        Args:
            sql: The SQL query to execute.
            params: Optional parameters for parameterized queries.

        Returns:
            List of dictionaries representing query result rows.

        Raises:
            ReadOnlyViolationError: If the query attempts a write operation.
            QueryExecutionError: If the query fails due to syntax errors, or
                missing database objects.
        """
        # Check for multi-statement queries
        cleaned_sql = re.sub(r"--.*?$", "", sql, flags=re.MULTILINE)
        cleaned_sql = re.sub(r"/\*.*?\*/", "", cleaned_sql, flags=re.DOTALL)
        if cleaned_sql.count(";") > 0:
            raise ReadOnlyViolationError("Multi-statement queries are not allowed")

        # Block PRAGMA statements explicitly
        sql_upper = sql.strip().upper()
        if sql_upper.startswith("PRAGMA"):
            raise ReadOnlyViolationError(f"PRAGMA statements are not allowed: {sql}")

        try:
            result = execute_read_query(self.config, sql, params)
            # Handle empty result sets
            if not result:
                return []

            # Convert tuples to dictionaries (execute_read_query returns tuples)
            columns = self._connection.execute(sql, params).description
            dicts = []
            for row in result:
                dict_row = {}
                for i, col in enumerate(columns):
                    dict_row[col[0]] = row[i]
                dicts.append(dict_row)
            return dicts
        except ReadOnlyViolationError:
            raise
        except DuckDbMcpError:
            raise
        except Exception as err:
            raise QueryExecutionError(str(err)) from err

    def list_tables(self) -> list[str]:
        """List all tables in the database.

        Returns:
            List of table names.

        Raises:
            QueryExecutionError: If the query fails.
        """
        try:
            result = execute_read_query(
                self.config,
                "SELECT table_name FROM information_schema."
                "tables WHERE table_type = 'BASE TABLE' "
                "ORDER BY table_name",
            )
            # execute_read_query returns tuples, use index-based access
            if result:
                return [row[0] for row in result]
            return []
        except Exception as err:
            raise QueryExecutionError(str(err)) from err

    def describe_table(self, table_name: str) -> dict[str, Any]:
        """Describe a table's schema.

        Args:
            table_name: The name of the table to describe.

        Returns:
            Dictionary containing column information with names and types.

        Raises:
            QueryExecutionError: If the table does not exist, or if the query fails.
        """
        try:
            result = execute_read_query(
                self.config,
                "SELECT column_name, data_type FROM information_schema."
                "columns WHERE table_name = ? ORDER BY ordinal_position",
                [table_name],
            )
            if not result:
                raise QueryExecutionError(f"Table not found: {table_name}")
            # execute_read_query returns tuples, use index-based access
            columns = {row[0]: row[1] for row in result}
            return {"columns": columns}
        except Exception as err:
            raise QueryExecutionError(str(err)) from err

    def run(self) -> int:
        """Run the server (for testing purposes).

        Returns:
            0 on successful completion.

        Raises:
            DuckDbMcpError: If startup or execution fails.
        """
        return 0
