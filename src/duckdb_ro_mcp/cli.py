from __future__ import annotations

import argparse
import sys
from pathlib import Path

from duckdb_ro_mcp.config import (
    DEFAULT_MEMORY_LIMIT,
    DEFAULT_QUERY_TIMEOUT,
    ServerConfig,
    validate_memory_limit,
    validate_query_timeout,
)
from duckdb_ro_mcp.server import create_server


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        prog="duckdb-ro-mcp", description="Read-only DuckDB MCP server"
    )

    parser.add_argument(
        "--duckdb-path",
        type=Path,
        required=True,
        help="Path to the DuckDB database file",
    )

    parser.add_argument(
        "--max-rows",
        type=str,
        default="1000",
        help="Maximum number of rows to return (default: 1000)",
    )

    parser.add_argument(
        "--memory-limit",
        type=str,
        default=DEFAULT_MEMORY_LIMIT,
        help=f"DuckDB memory limit (default: {DEFAULT_MEMORY_LIMIT})",
    )

    parser.add_argument(
        "--query-timeout",
        type=str,
        default=str(DEFAULT_QUERY_TIMEOUT),
        help=f"Query timeout in seconds (default: {DEFAULT_QUERY_TIMEOUT})",
    )

    try:
        args = parser.parse_args(argv)
    except SystemExit as err:
        if err.code == 0:
            sys.exit(0)
        if err.code == 2:
            print("Missing required argument", file=sys.stderr)
            sys.exit(1)
        raise

    # Validate max-rows is a positive integer
    try:
        max_rows = int(args.max_rows)
        if max_rows <= 0:
            raise ValueError("max-rows must be positive")
    except ValueError:
        print(f"Invalid max-rows value: {args.max_rows}", file=sys.stderr)
        sys.exit(1)

    try:
        memory_limit = validate_memory_limit(args.memory_limit)
    except ValueError:
        print(f"Invalid memory-limit value: {args.memory_limit}", file=sys.stderr)
        sys.exit(1)

    try:
        query_timeout = validate_query_timeout(float(args.query_timeout))
    except ValueError:
        print(f"Invalid query-timeout value: {args.query_timeout}", file=sys.stderr)
        sys.exit(1)

    return argparse.Namespace(
        duckdb_path=args.duckdb_path,
        max_rows=max_rows,
        memory_limit=memory_limit,
        query_timeout=query_timeout,
    )


def main(argv: list[str] | None = None) -> int:
    """Main entry point for the CLI."""
    try:
        args = parse_args(argv)

        config = ServerConfig(
            duckdb_path=args.duckdb_path,
            max_rows=args.max_rows,
            memory_limit=args.memory_limit,
            query_timeout=args.query_timeout,
        )

        server = create_server(config)
        return server.run()

    except SystemExit as err:
        if err.code == 2:
            print("Invalid option", file=sys.stderr)
            return 1
        return int(err.code) if err.code is not None else 1

    except Exception as err:
        if "Database file not found" in str(err):
            print("Database not found", file=sys.stderr)
            return 1
        raise
