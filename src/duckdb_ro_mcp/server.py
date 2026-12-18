from __future__ import annotations

from typing import Any

from duckdb_ro_mcp.config import ServerConfig
from duckdb_ro_mcp.db import ensure_database_exists, execute_read_query
from duckdb_ro_mcp.exceptions import DuckDbMcpError, QueryExecutionError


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
        ensure_database_exists(config.duckdb_path)
        self.config = config

    def run_query(
        self,
        sql: str,
        params: list[Any] | tuple[Any, ...] | None = None,
    ) -> list[dict[str, Any]]:
        """Execute a read-only SQL query and return results.

        Args:
            sql: The SQL query to execute.
            params: Optional parameters for parameterized queries.

        Returns:
            List of dictionaries representing rows.

        Raises:
            ReadOnlyViolationError: If the query attempts a write operation.
            QueryExecutionError: If the query fails due to syntax errors, or
                missing database objects.
        """
        result = self.run_query_with_metadata(sql, params)
        columns = result["columns"]
        return [dict(zip(columns, row, strict=True)) for row in result["rows"]]

    def run_query_with_metadata(
        self,
        sql: str,
        params: list[Any] | tuple[Any, ...] | None = None,
    ) -> dict[str, Any]:
        """Execute a read-only SQL query and return results with metadata.

        Args:
            sql: The SQL query to execute.
            params: Optional parameters for parameterized queries.

        Returns:
            Dictionary with 'columns', 'rows', and 'truncated' fields.

        Raises:
            ReadOnlyViolationError: If the query attempts a write operation.
            QueryExecutionError: If the query fails due to syntax errors, or
                missing database objects.
        """
        return execute_read_query(self.config, sql, params)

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
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_type = 'BASE TABLE' "
                "ORDER BY table_name",
            )
            return [row[0] for row in result["rows"]]
        except DuckDbMcpError:
            raise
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
                "SELECT column_name, data_type FROM information_schema.columns "
                "WHERE table_name = ? ORDER BY ordinal_position",
                [table_name],
            )
            rows = result["rows"]
            if not rows:
                raise QueryExecutionError(f"Table not found: {table_name}")

            return {"columns": {row[0]: row[1] for row in rows}}
        except DuckDbMcpError:
            raise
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
