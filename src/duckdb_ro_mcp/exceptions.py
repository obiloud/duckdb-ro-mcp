from __future__ import annotations

from enum import StrEnum


class ErrorCode(StrEnum):
    QUERY_TIMEOUT = "QUERY_TIMEOUT"
    MEMORY_LIMIT = "MEMORY_LIMIT"
    READ_ONLY_VIOLATION = "READ_ONLY_VIOLATION"
    INVALID_QUERY = "INVALID_QUERY"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class DuckDbMcpError(Exception):
    """Base error for the DuckDB read-only MCP server."""

    code: ErrorCode = ErrorCode.INTERNAL_ERROR

    def __init__(self, message: str, code: ErrorCode | None = None) -> None:
        super().__init__(message)
        if code is not None:
            self.code = code


class DatabaseNotFoundError(DuckDbMcpError):
    """Raised when the configured DuckDB database file does not exist."""

    code = ErrorCode.INVALID_QUERY

    def __init__(self, message: str) -> None:
        super().__init__(message, code=self.code)


class ReadOnlyViolationError(DuckDbMcpError):
    """Raised when a write operation is attempted against a read-only database."""

    code = ErrorCode.READ_ONLY_VIOLATION

    def __init__(self, message: str) -> None:
        super().__init__(message, code=self.code)


class QueryExecutionError(DuckDbMcpError):
    """Raised when a query fails to execute against the database."""

    code = ErrorCode.INVALID_QUERY

    def __init__(self, message: str, code: ErrorCode | None = None) -> None:
        resolved_code = code if code is not None else self.code
        super().__init__(message, code=resolved_code)
