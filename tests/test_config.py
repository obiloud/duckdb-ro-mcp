from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from duckdb_ro_mcp.config import ServerConfig
from duckdb_ro_mcp.exceptions import (
    DatabaseNotFoundError,
    DuckDbMcpError,
    QueryExecutionError,
    ReadOnlyViolationError,
)


def test_from_env_parses_path_and_default_max_rows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DUCKDB_PATH", "/tmp/ro.db")
    config = ServerConfig.from_env()

    assert config.duckdb_path == Path("/tmp/ro.db")
    assert config.max_rows == 1000


def test_from_env_parses_positive_max_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DUCKDB_PATH", "/tmp/ro.db")
    monkeypatch.setenv("DUCKDB_MAX_ROWS", "250")

    config = ServerConfig.from_env()

    assert config.max_rows == 250


def test_from_env_raises_when_path_is_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DUCKDB_PATH", raising=False)

    with pytest.raises(ValueError, match="non-empty"):
        ServerConfig.from_env()


def test_from_env_raises_when_path_is_whitespace_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DUCKDB_PATH", "   ")

    with pytest.raises(ValueError, match="non-empty"):
        ServerConfig.from_env()


def test_from_env_raises_when_max_rows_is_zero(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DUCKDB_PATH", "/tmp/ro.db")
    monkeypatch.setenv("DUCKDB_MAX_ROWS", "0")

    with pytest.raises(ValueError):
        ServerConfig.from_env()


def test_from_env_raises_when_max_rows_is_negative(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DUCKDB_PATH", "/tmp/ro.db")
    monkeypatch.setenv("DUCKDB_MAX_ROWS", "-5")

    with pytest.raises(ValueError):
        ServerConfig.from_env()


def test_from_env_raises_when_max_rows_is_non_integer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DUCKDB_PATH", "/tmp/ro.db")
    monkeypatch.setenv("DUCKDB_MAX_ROWS", "abc")

    with pytest.raises(ValueError):
        ServerConfig.from_env()


def test_server_config_is_immutable(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DUCKDB_PATH", str(tmp_path / "test.duckdb"))

    config = ServerConfig.from_env()

    with pytest.raises(FrozenInstanceError):
        setattr(config, "duckdb_path", tmp_path)  # noqa: B010


def test_domain_exceptions_inherit_from_duckdb_mcp_error() -> None:
    assert issubclass(DatabaseNotFoundError, DuckDbMcpError)
    assert issubclass(ReadOnlyViolationError, DuckDbMcpError)
    assert issubclass(QueryExecutionError, DuckDbMcpError)


def test_domain_exceptions_instantiate_with_message(tmp_path: Path) -> None:
    path = tmp_path / "ro.db"

    assert isinstance(DatabaseNotFoundError(str(path)), DuckDbMcpError)
    assert isinstance(ReadOnlyViolationError("read-only"), DuckDbMcpError)
    assert isinstance(QueryExecutionError("bad query"), DuckDbMcpError)
