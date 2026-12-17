# Project Coding Conventions

## Tooling & Environment
- Manage all dependencies, scripts, and execution exclusively through `uv` (`uv run pytest`, `uv run ruff check`, `uv run ruff format`). Never suggest `pip`, `poetry`, or `python -m` directly.
- Target Python 3.12+ syntax: use built-in generics (`list[str]`, `dict[str, Any]`) and union operators (`str | None`) instead of `typing.List`, `typing.Dict`, or `typing.Optional`.
- Use `pathlib.Path` for all filesystem paths; never use `os.path`.

## Strict Typing & Data Modeling
- Add complete parameter and return type annotations on every function, method, and fixture.
- Avoid `Any` unless interfacing with untyped third-party libraries (such as raw DuckDB row tuples); narrow types explicitly before use.
- Model structured inputs, outputs, and configuration with `pydantic.BaseModel` or `dataclasses` (`frozen=True, slots=True` for immutable internal state).
- Raise specific domain exceptions rather than returning error tuples or silent `None` values on failure.

## MCP Server Architecture
- Keep MCP `@mcp.tool()` and `@mcp.resource()` handlers thin: validate inputs via typed parameters or Pydantic models, delegate business/database logic to pure service functions, and return structured, deterministic data.
- Write clear, concise docstrings and `Field(description=...)` annotations on every MCP tool and parameter—LLMs rely on these schemas to invoke tools accurately.
- Never write debug output or logs to `stdout` (which corrupts the MCP stdio JSON-RPC transport); log exclusively to `stderr` or Python's `logging` module configured for `stderr`.

## DuckDB Read-Only Safety & Query Guardrails
- Always open DuckDB connections with `read_only=True` and verify the target `.duckdb` file exists before connecting so missing paths fail fast with a clear domain error.
- Reject non-read-only SQL statements (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `CREATE`, `ALTER`, `COPY`, `ATTACH`, `DETACH`, `INSTALL`, `LOAD`, `EXPORT`, `IMPORT`, `CALL`, or `PRAGMA` mutations) and multi-statement queries before execution.
- Use parameterized query bindings (`?` or `$1`) for all dynamic filter values—never interpolate untrusted strings into SQL. Validate table/schema identifiers against catalog metadata (`information_schema` or `SHOW TABLES`) before quoting them.
- Enforce a hard row limit (defaulting to a configurable ceiling such as `1000` rows) on every query result so large analytical scans cannot flood the MCP client's context window.

## Ruff Formatting & Linting
- Follow Ruff defaults: 88-character line length, double quotes for strings, and sorted imports (`I` rules).
- Keep functions small, cohesive, and single-purpose; avoid deep nesting via early returns.
- Do not add redundant comments explaining obvious code; document only non-obvious invariants, protocol constraints, or edge cases.

## Test-Driven Development (TDD) & Testing (`pytest`)
- Follow strict TDD: always write or update `pytest` tests first before creating or modifying production implementation code.
- Work in small Red-Green-Refactor cycles:
  1. **Red:** Add `test_*` functions covering expected behavior and failure/edge cases before the target module or function exists (or before adding new behavior), and confirm they fail as expected.
  2. **Green:** Implement the minimal production code required to pass the tests and satisfy `ruff`.
  3. **Refactor:** Clean up structure and typing while keeping tests and `ruff` green.
- Write tests as standalone `test_*` functions using plain `assert` statements (no `unittest.TestCase` subclasses).
- Use `pytest` fixtures (`tmp_path`, `monkeypatch`) for test isolation and temporary DuckDB database files (creating a populated `.duckdb` file in a setup fixture, then querying it via `read_only=True` connections).
- Cover both valid tool invocations and edge/error cases (missing database file, blocked write/DDL queries, multi-statement injection attempts, row limit truncation, and empty result sets).

## Aider Edit Discipline
- Emit minimal `SEARCH/REPLACE` blocks with 2–3 lines of exact surrounding context.
- During a test-authoring step, only create or edit test files (`tests/test_*.py`); do not create or modify `src/` files until explicitly asked for the implementation step.
- Keep edits strictly scoped to the requested files and functions; do not introduce unrequested dependencies, abstractions, or changes to existing public signatures.
- Never truncate existing functions or insert placeholder comments such as `# ... existing code ...`.