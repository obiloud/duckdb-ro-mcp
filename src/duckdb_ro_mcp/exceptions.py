class DuckDbMcpError(Exception):
    """Base error for the DuckDB read-only MCP server."""

    def __init__(self, message: str) -> None:
        super().__init__(message)


class DatabaseNotFoundError(DuckDbMcpError):
    """Raised when the configured DuckDB database file does not exist."""

    def __init__(self, message: str) -> None:
        super().__init__(message)


class ReadOnlyViolationError(DuckDbMcpError):
    """Raised when a write operation is attempted against a read-only database."""

    def __init__(self, message: str) -> None:
        super().__init__(message)


class QueryExecutionError(DuckDbMcpError):
    """Raised when a query fails to execute against the database."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
