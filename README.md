# duckdb-ro-mcp

A read-only Model Context Protocol (MCP) server for DuckDB databases, built with strict guardrails, bounded results, and deterministic error reporting.

## Features

- **Strict Read-Only Enforcement**: Connects in `read_only=True` mode and rejects write/DDL operations (`INSERT`, `UPDATE`, `DELETE`, `CREATE`, `DROP`, `ATTACH`, etc.).
- **Resource Guardrails**: Enforces configurable DuckDB memory limits and per-query timeouts with clean cancellation and connection recovery.
- **Typed Error Mapping**: Normalizes failures into deterministic, non-leaky MCP error responses (`QUERY_TIMEOUT`, `MEMORY_LIMIT`, `READ_ONLY_VIOLATION`, `INVALID_QUERY`, `INTERNAL_ERROR`).
- **Bounded Output**: Caps returned row and payload sizes to keep LLM context usage predictable.

## Requirements

- Python 3.11+
- [`uv`](https://docs.astral.sh/uv/)

## Installation

```bash
uv sync
```

## Usage

Run the server over stdio against a DuckDB file:
```
uv run duckdb-ro-mcp --db-path /path/to/data.duckdb --readonly
```

## MCP Client Configuration

Add the following to your MCP client config (for example, Claude Desktop or another stdio-compatible host):
```
{
  "mcpServers": {
    "duckdb-ro": {
      "command": "uv",
      "args": [
        "run",
        "--directory",
        "/path/to/duckdb-ro-mcp",
        "duckdb-ro-mcp",
        "--db-path",
        "/path/to/data.duckdb",
        "--readonly"
      ]
    }
  }
}
```

## Interactive Testing (MCP Inspector)
```
npx @modelcontextprotocol/inspector uv run duckdb-ro-mcp --db-path /path/to/sample.duckdb --readonly
```

## Development & Verification

Run formatting, linting, type checking, and the test suite:
```
uv run ruff format --check
uv run ruff check
uv run pyright
uv run pytest -q --tb=short
```