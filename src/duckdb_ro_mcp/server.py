from __future__ import annotations

import base64
import json
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from mcp import types
from mcp.server.fastmcp import FastMCP

from duckdb_ro_mcp.config import ServerConfig
from duckdb_ro_mcp.db import ensure_database_exists, execute_read_query
from duckdb_ro_mcp.exceptions import DuckDbMcpError, ErrorCode, QueryExecutionError


def _json_default(obj: Any) -> Any:
    """Convert DuckDB-returned Python values into JSON-serializable types."""
    if isinstance(obj, datetime | date | time):
        return obj.isoformat()
    if isinstance(obj, Decimal):
        return float(obj)
    if isinstance(obj, bytes | bytearray | memoryview):
        return base64.b64encode(bytes(obj)).decode("ascii")
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


def serialize_json_payload(payload: Any) -> str:
    """Serialize a query payload to JSON using DuckDB type conversions."""
    return json.dumps(payload, default=_json_default)


def create_server(config: ServerConfig) -> DuckDbMcpServer:
    """Create and return a read-only DuckDB MCP server.

    Args:
        config: Server configuration containing database path and max_rows limit.

    Returns:
        A configured DuckDbMcpServer instance.

    Raises:
        DatabaseNotFoundError: If the configured database file does not exist.
    """
    return DuckDbMcpServer(config)


class DuckDbMcpServer:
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
                "WHERE table_type IN ('BASE TABLE', 'VIEW') "
                "ORDER BY table_name",
            )
            return [row[0] for row in result["rows"]]
        except DuckDbMcpError:
            raise
        except Exception as err:
            err_msg = str(err)
            code = ErrorCode.INTERNAL_ERROR
            if "timed out" in err_msg.lower():
                code = ErrorCode.QUERY_TIMEOUT
            elif "memory" in err_msg.lower():
                code = ErrorCode.MEMORY_LIMIT
            raise QueryExecutionError(err_msg, code=code) from err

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
            err_msg = str(err)
            code = ErrorCode.INTERNAL_ERROR
            if "timed out" in err_msg.lower():
                code = ErrorCode.QUERY_TIMEOUT
            elif "memory" in err_msg.lower():
                code = ErrorCode.MEMORY_LIMIT
            raise QueryExecutionError(err_msg, code=code) from err

    def run(self) -> int:
        """Run the server using stdio transport.

        Returns:
            0 on successful completion.

        Raises:
            DuckDbMcpError: If startup or execution fails.
        """
        mcp = FastMCP("duckdb-ro-mcp")

        @mcp.tool()
        def duckdb_read_query(
            sql: str,
            params: list[Any] | tuple[Any, ...] | None = None,
        ) -> Any:
            """Execute a read-only SQL query against the DuckDB database."""
            try:
                result = self.run_query_with_metadata(sql, params)
                return serialize_json_payload(result)
            except DuckDbMcpError as err:
                error_payload = {
                    "error": str(err),
                    "code": getattr(err, "code", ErrorCode.INTERNAL_ERROR),
                }
                return types.CallToolResult(
                    content=[
                        types.TextContent(type="text", text=json.dumps(error_payload))
                    ],
                    isError=True,
                )
            except Exception as err:
                err_msg = str(err)
                code = ErrorCode.INTERNAL_ERROR
                if "timed out" in err_msg.lower():
                    code = ErrorCode.QUERY_TIMEOUT
                elif "memory" in err_msg.lower():
                    code = ErrorCode.MEMORY_LIMIT
                error_payload = {
                    "error": err_msg,
                    "code": code,
                }
                return types.CallToolResult(
                    content=[
                        types.TextContent(type="text", text=json.dumps(error_payload))
                    ],
                    isError=True,
                )

        @mcp.tool()
        def duckdb_list_tables() -> Any:
            """List all tables in the database."""
            try:
                tables = self.list_tables()
                return json.dumps(tables)
            except DuckDbMcpError as err:
                error_payload = {
                    "error": str(err),
                    "code": getattr(err, "code", ErrorCode.INTERNAL_ERROR),
                }
                return types.CallToolResult(
                    content=[
                        types.TextContent(type="text", text=json.dumps(error_payload))
                    ],
                    isError=True,
                )
            except Exception as err:
                err_msg = str(err)
                code = ErrorCode.INTERNAL_ERROR
                if "timed out" in err_msg.lower():
                    code = ErrorCode.QUERY_TIMEOUT
                elif "memory" in err_msg.lower():
                    code = ErrorCode.MEMORY_LIMIT
                error_payload = {
                    "error": err_msg,
                    "code": code,
                }
                return types.CallToolResult(
                    content=[
                        types.TextContent(type="text", text=json.dumps(error_payload))
                    ],
                    isError=True,
                )

        @mcp.tool()
        def duckdb_describe_table(table_name: str) -> Any:
            """Describe a table's schema."""
            try:
                desc = self.describe_table(table_name)
                return json.dumps(desc)
            except DuckDbMcpError as err:
                error_payload = {
                    "error": str(err),
                    "code": getattr(err, "code", ErrorCode.INTERNAL_ERROR),
                }
                return types.CallToolResult(
                    content=[
                        types.TextContent(type="text", text=json.dumps(error_payload))
                    ],
                    isError=True,
                )
            except Exception as err:
                err_msg = str(err)
                code = ErrorCode.INTERNAL_ERROR
                if "timed out" in err_msg.lower():
                    code = ErrorCode.QUERY_TIMEOUT
                elif "memory" in err_msg.lower():
                    code = ErrorCode.MEMORY_LIMIT
                error_payload = {
                    "error": err_msg,
                    "code": code,
                }
                return types.CallToolResult(
                    content=[
                        types.TextContent(type="text", text=json.dumps(error_payload))
                    ],
                    isError=True,
                )

        mcp.run(transport="stdio")
        return 0
