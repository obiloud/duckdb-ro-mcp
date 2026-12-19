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

```bash
uv run --no-sync duckdb-ro-mcp --duckdb-path /path/to/data.duckdb
```

### CLI Options

| Flag | Required | Default | Description |
| --- | --- | --- | --- |
| `--duckdb-path` | Yes | — | Path to the DuckDB database file |
| `--max-rows` | No | `1000` | Maximum number of rows to return |
| `--memory-limit` | No | `512MB` | DuckDB memory limit |
| `--query-timeout` | No | `30.0` | Query timeout in seconds |

### Available MCP Tools

- `duckdb_list_tables`: List available tables and views in the database.
- `duckdb_describe_table`: Inspect column names and types for a table or view.
- `duckdb_read_query`: Execute a bounded read-only SQL query and return JSON results (`rows`, `truncated`, etc.).

## MCP Client Configuration

Add the following to your MCP client config (for example, Claude Desktop or another stdio-compatible host):

```json
{
  "mcpServers": {
    "duckdb-ro": {
      "command": "uv",
      "args": [
        "run",
        "--no-sync",
        "--directory",
        "/path/to/duckdb-ro-mcp",
        "duckdb-ro-mcp",
        "--duckdb-path",
        "/path/to/data.duckdb",
        "--max-rows",
        "1000",
        "--memory-limit",
        "512MB",
        "--query-timeout",
        "30.0"
      ]
    }
  }
}
```

## Interactive Testing (MCP Inspector)

1. Start MCP Inspector:

   ```bash
   npx @modelcontextprotocol/inspector
   ```

2. In the Inspector UI, configure a **STDIO** connection:
   - **Command**: `uv`
   - **Arguments**: `run --no-sync duckdb-ro-mcp --duckdb-path /absolute/path/to/sample.duckdb`

   *(Alternatively, point **Command** directly at `.venv/bin/duckdb-ro-mcp` and pass `--duckdb-path /absolute/path/to/sample.duckdb` in **Arguments**.)*

### Testing with a Parquet File

`--duckdb-path` expects a `.duckdb` database file rather than a `.parquet` file directly. To expose a Parquet file as a queryable view (so `duckdb_list_tables` and `duckdb_describe_table` see it):

```bash
uv run python -c "
import duckdb
con = duckdb.connect('inspector_sample.duckdb')
con.execute(\"CREATE OR REPLACE VIEW sample AS SELECT * FROM read_parquet('sample.parquet')\")
con.close()
"
```

You can also query a Parquet file directly inside `duckdb_read_query`:

```sql
SELECT * FROM read_parquet('/absolute/path/to/sample.parquet') LIMIT 10;
```

## Development & Verification

Run formatting, linting, type checking, and the test suite:

```bash
uv run ruff format --check
uv run ruff check
uv run pyright
uv run pytest -q --tb=short
```