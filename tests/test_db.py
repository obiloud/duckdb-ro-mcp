from pathlib import Path

import duckdb
import pytest

from duckdb_ro_mcp.cli import parse_args
from duckdb_ro_mcp.config import (
    DEFAULT_MEMORY_LIMIT,
    DEFAULT_QUERY_TIMEOUT,
    ServerConfig,
)
from duckdb_ro_mcp.db import execute_read_query
from duckdb_ro_mcp.exceptions import (
    DatabaseNotFoundError,
    DuckDbMcpError,
    QueryExecutionError,
    ReadOnlyViolationError,
)


@pytest.fixture
def temp_db_file(tmp_path: Path) -> Path:
    """Create a temporary DuckDB database file with sample data."""
    db_path = tmp_path / "test.db"
    con = duckdb.connect(str(db_path))
    con.execute("CREATE TABLE users (id INTEGER, name TEXT, age INTEGER)")
    con.execute(
        "INSERT INTO users VALUES (1, 'Alice', 30), (2, 'Bob', 25), (3, 'Charlie', 35)"
    )
    con.close()
    return db_path


@pytest.fixture
def config(temp_db_file: Path) -> ServerConfig:
    """Create a valid server config pointing to the temp database."""
    return ServerConfig(duckdb_path=temp_db_file, max_rows=100)


def _create_numbers_config(
    db_path: Path, row_count: int, max_rows: int
) -> ServerConfig:
    """Create a temporary database with sequential integer rows."""
    con = duckdb.connect(str(db_path))
    con.execute("CREATE TABLE numbers (id INTEGER)")
    con.executemany(
        "INSERT INTO numbers VALUES (?)",
        [(i,) for i in range(row_count)],
    )
    con.close()
    return ServerConfig(duckdb_path=db_path, max_rows=max_rows)


def test_missing_database_raises_database_not_found_error() -> None:
    """Test that missing database path raises DatabaseNotFoundError."""
    config = ServerConfig(duckdb_path=Path("/nonexistent/path/to/db.duckdb"))

    with pytest.raises(DatabaseNotFoundError) as exc_info:
        execute_read_query(config, "SELECT 1")

    assert isinstance(exc_info.value, DuckDbMcpError)


def test_valid_select_returns_expected_rows(config: ServerConfig) -> None:
    """Test that valid SELECT queries return expected rows."""
    result = execute_read_query(config, "SELECT * FROM users ORDER BY id")

    assert len(result["rows"]) == 3
    assert result["rows"][0] == (1, "Alice", 30)
    assert result["rows"][1] == (2, "Bob", 25)
    assert result["rows"][2] == (3, "Charlie", 35)


def test_empty_result_set_returns_empty_list(config: ServerConfig) -> None:
    """Test that queries with no results return empty list."""
    result = execute_read_query(config, "SELECT * FROM users WHERE age > 100")

    assert len(result["rows"]) == 0


def test_parameterized_query_binds_safely(config: ServerConfig) -> None:
    """Test that parameterized queries bind parameters safely."""
    # Test with list of parameters
    result = execute_read_query(config, "SELECT * FROM users WHERE id = ?", [1])
    assert len(result["rows"]) == 1
    assert result["rows"][0] == (1, "Alice", 30)

    # Test with tuple of parameters
    result = execute_read_query(config, "SELECT * FROM users WHERE name = ?", ("Bob",))
    assert len(result["rows"]) == 1
    assert result["rows"][0] == (2, "Bob", 25)


def test_max_rows_caps_result_set(tmp_path: Path) -> None:
    """Test that max_rows caps or truncates returned rows."""
    large_config = _create_numbers_config(tmp_path / "large_test.db", 100, max_rows=50)

    result = execute_read_query(large_config, "SELECT * FROM numbers ORDER BY id")

    assert len(result["rows"]) == 50
    assert result["rows"][-1][0] == 49


def test_insert_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that INSERT statements raise ReadOnlyViolationError."""
    with pytest.raises(ReadOnlyViolationError) as exc_info:
        execute_read_query(config, "INSERT INTO users VALUES (4, 'Dave', 40)")

    assert isinstance(exc_info.value, DuckDbMcpError)


def test_update_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that UPDATE statements raise ReadOnlyViolationError."""
    with pytest.raises(ReadOnlyViolationError):
        execute_read_query(config, "UPDATE users SET age = 31 WHERE id = 1")


def test_delete_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that DELETE statements raise ReadOnlyViolationError."""
    with pytest.raises(ReadOnlyViolationError):
        execute_read_query(config, "DELETE FROM users WHERE id = 1")


def test_drop_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that DROP statements raise ReadOnlyViolationError."""
    with pytest.raises(ReadOnlyViolationError):
        execute_read_query(config, "DROP TABLE users")


def test_create_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that CREATE statements raise ReadOnlyViolationError."""
    with pytest.raises(ReadOnlyViolationError):
        execute_read_query(config, "CREATE TABLE new_table (id INTEGER)")


def test_alter_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that ALTER statements raise ReadOnlyViolationError."""
    with pytest.raises(ReadOnlyViolationError):
        execute_read_query(config, "ALTER TABLE users ADD COLUMN email TEXT")


def test_attach_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that ATTACH statements raise ReadOnlyViolationError."""
    with pytest.raises(ReadOnlyViolationError):
        execute_read_query(config, "ATTACH DATABASE '/tmp/other.duckdb' AS other")


def test_detach_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that DETACH statements raise ReadOnlyViolationError."""
    with pytest.raises(ReadOnlyViolationError):
        execute_read_query(config, "DETACH DATABASE other")


def test_install_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that INSTALL statements raise ReadOnlyViolationError."""
    with pytest.raises(ReadOnlyViolationError):
        execute_read_query(config, "INSTALL httpfs")


def test_load_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that LOAD statements raise ReadOnlyViolationError."""
    with pytest.raises(ReadOnlyViolationError):
        execute_read_query(config, "LOAD extension")


def test_export_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that EXPORT statements raise ReadOnlyViolationError."""
    with pytest.raises(ReadOnlyViolationError):
        execute_read_query(config, "EXPORT TO '/tmp/output.csv' AS CSV")


def test_import_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that IMPORT statements raise ReadOnlyViolationError."""
    with pytest.raises(ReadOnlyViolationError):
        execute_read_query(config, "IMPORT FROM '/tmp/input.csv'")


def test_call_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that CALL statements raise ReadOnlyViolationError."""
    with pytest.raises(ReadOnlyViolationError):
        execute_read_query(config, "CALL some_function()")


def test_pragma_mutating_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that mutating PRAGMA statements raise ReadOnlyViolationError."""
    with pytest.raises(ReadOnlyViolationError):
        execute_read_query(config, "PRAGMA enable_write")


def test_multi_statement_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that multi-statement SQL raises ReadOnlyViolationError."""
    with pytest.raises(ReadOnlyViolationError):
        execute_read_query(
            config, "SELECT 1; SELECT 2; INSERT INTO users VALUES (4, 'Dave', 40)"
        )


def test_invalid_sql_syntax_raises_query_execution_error(config: ServerConfig) -> None:
    """Test that invalid SQL syntax raises QueryExecutionError."""
    with pytest.raises(QueryExecutionError) as exc_info:
        execute_read_query(config, "SELECT * FROM")

    assert isinstance(exc_info.value, DuckDbMcpError)


def test_nonexistent_table_raises_query_execution_error(config: ServerConfig) -> None:
    """Test that queries on nonexistent tables raise QueryExecutionError."""
    with pytest.raises(QueryExecutionError):
        execute_read_query(config, "SELECT * FROM nonexistent_table")


def test_nonexistent_column_raises_query_execution_error(config: ServerConfig) -> None:
    """Test that queries on nonexistent columns raise QueryExecutionError."""
    with pytest.raises(QueryExecutionError):
        execute_read_query(config, "SELECT nonexistent_column FROM users")


def test_catalog_query_returns_expected_rows(config: ServerConfig) -> None:
    """Test that read-only catalog queries work correctly."""
    result = execute_read_query(
        config,
        "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main'",
    )

    # Should return at least the users table
    assert len(result["rows"]) >= 1
    table_names = [row[0] for row in result["rows"]]
    assert "users" in table_names


class TestTruncatedMetadata:
    """Test truncated metadata on capped read queries."""

    def test_empty_result_set_returns_truncated_false(
        self, config: ServerConfig
    ) -> None:
        """Empty results should have truncated=False."""
        result = execute_read_query(config, "SELECT * FROM users WHERE age > 100")

        assert len(result["rows"]) == 0
        assert result["truncated"] is False

    def test_max_rows_minus_one_returns_truncated_false(self, tmp_path: Path) -> None:
        """Results with max_rows-1 rows should have truncated=False."""
        small_config = _create_numbers_config(
            tmp_path / "small_test.db", 99, max_rows=100
        )

        result = execute_read_query(small_config, "SELECT * FROM numbers ORDER BY id")

        assert len(result["rows"]) == 99
        assert result["truncated"] is False

    def test_max_rows_returns_truncated_false(self, tmp_path: Path) -> None:
        """Results with exactly max_rows rows should have truncated=False."""
        exact_config = _create_numbers_config(
            tmp_path / "exact_test.db", 100, max_rows=100
        )

        result = execute_read_query(exact_config, "SELECT * FROM numbers ORDER BY id")

        assert len(result["rows"]) == 100
        assert result["truncated"] is False

    def test_max_rows_plus_one_returns_truncated_true(self, tmp_path: Path) -> None:
        """Results exceeding max_rows should have truncated=True."""
        large_config = _create_numbers_config(
            tmp_path / "large_test2.db", 105, max_rows=100
        )

        result = execute_read_query(large_config, "SELECT * FROM numbers ORDER BY id")

        assert len(result["rows"]) == 100
        assert result["truncated"] is True


class TestMemoryLimitAndQueryTimeoutConfig:
    """Test memory_limit and query_timeout configuration and validation."""

    def test_server_config_defaults(self, temp_db_file: Path) -> None:
        """ServerConfig sets sensible defaults for memory_limit and query_timeout."""
        cfg = ServerConfig(duckdb_path=temp_db_file)

        assert cfg.memory_limit == DEFAULT_MEMORY_LIMIT
        assert cfg.query_timeout == DEFAULT_QUERY_TIMEOUT

    @pytest.mark.parametrize(
        "memory_limit",
        ["256MB", "1GiB", "1.5GB", "50%", " 128MiB "],
    )
    def test_server_config_accepts_valid_memory_limit(
        self, temp_db_file: Path, memory_limit: str
    ) -> None:
        """Valid DuckDB memory_limit values should be accepted."""
        cfg = ServerConfig(duckdb_path=temp_db_file, memory_limit=memory_limit)

        assert cfg.memory_limit == memory_limit

    @pytest.mark.parametrize(
        "memory_limit",
        ["", "   ", "0MB", "-100MB", "invalid", "512XB", "512MB; DROP TABLE users"],
    )
    def test_server_config_rejects_invalid_memory_limit(
        self, temp_db_file: Path, memory_limit: str
    ) -> None:
        """Invalid memory_limit values should raise ValueError."""
        with pytest.raises(ValueError, match="memory_limit"):
            ServerConfig(duckdb_path=temp_db_file, memory_limit=memory_limit)

    @pytest.mark.parametrize(
        "query_timeout",
        [0, -1, -0.5, float("nan"), float("inf"), float("-inf"), True],
    )
    def test_server_config_rejects_invalid_query_timeout(
        self, temp_db_file: Path, query_timeout: float
    ) -> None:
        """Non-positive, non-finite, or boolean timeouts should raise ValueError."""
        with pytest.raises(ValueError, match="query_timeout"):
            ServerConfig(duckdb_path=temp_db_file, query_timeout=query_timeout)

    def test_from_env_parses_memory_limit_and_query_timeout(
        self, temp_db_file: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """from_env parses DUCKDB_MEMORY_LIMIT and DUCKDB_QUERY_TIMEOUT."""
        monkeypatch.setenv("DUCKDB_PATH", str(temp_db_file))
        monkeypatch.setenv("DUCKDB_MEMORY_LIMIT", "256MiB")
        monkeypatch.setenv("DUCKDB_QUERY_TIMEOUT", "12.5")

        cfg = ServerConfig.from_env()

        assert cfg.memory_limit == "256MiB"
        assert cfg.query_timeout == 12.5

    def test_from_env_rejects_invalid_memory_limit(
        self, temp_db_file: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """from_env raises ValueError on invalid DUCKDB_MEMORY_LIMIT."""
        monkeypatch.setenv("DUCKDB_PATH", str(temp_db_file))
        monkeypatch.setenv("DUCKDB_MEMORY_LIMIT", "not-a-size")

        with pytest.raises(ValueError, match="DUCKDB_MEMORY_LIMIT"):
            ServerConfig.from_env()

    def test_from_env_rejects_invalid_query_timeout(
        self, temp_db_file: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """from_env raises ValueError on invalid DUCKDB_QUERY_TIMEOUT."""
        monkeypatch.setenv("DUCKDB_PATH", str(temp_db_file))
        monkeypatch.setenv("DUCKDB_QUERY_TIMEOUT", "-5")

        with pytest.raises(ValueError, match="DUCKDB_QUERY_TIMEOUT"):
            ServerConfig.from_env()

    def test_cli_parse_args_accepts_memory_limit_and_query_timeout(
        self, temp_db_file: Path
    ) -> None:
        """parse_args parses --memory-limit and --query-timeout flags."""
        args = parse_args(
            [
                "--duckdb-path",
                str(temp_db_file),
                "--memory-limit",
                "256MiB",
                "--query-timeout",
                "5.5",
            ]
        )

        assert args.memory_limit == "256MiB"
        assert args.query_timeout == 5.5

    def test_cli_parse_args_rejects_invalid_memory_limit(
        self, temp_db_file: Path
    ) -> None:
        """parse_args exits with code 1 on invalid --memory-limit."""
        with pytest.raises(SystemExit) as exc_info:
            parse_args(
                ["--duckdb-path", str(temp_db_file), "--memory-limit", "bad-limit"]
            )

        assert exc_info.value.code == 1

    def test_cli_parse_args_rejects_invalid_query_timeout(
        self, temp_db_file: Path
    ) -> None:
        """parse_args exits with code 1 on invalid --query-timeout."""
        with pytest.raises(SystemExit) as exc_info:
            parse_args(["--duckdb-path", str(temp_db_file), "--query-timeout", "0"])

        assert exc_info.value.code == 1


class TestMemoryLimitAndTimeoutEnforcement:
    """Test runtime memory_limit and query_timeout enforcement in db.py."""

    def test_memory_limit_is_configured_on_connection(self, temp_db_file: Path) -> None:
        """DuckDB connection applies the configured memory_limit setting."""
        cfg = ServerConfig(duckdb_path=temp_db_file, memory_limit="128MiB")

        result = execute_read_query(cfg, "SELECT current_setting('memory_limit')")

        assert result["rows"] == [("128.0 MiB",)]

    def test_fast_query_succeeds_under_timeout(self, temp_db_file: Path) -> None:
        """Normal fast queries succeed when query_timeout is configured."""
        cfg = ServerConfig(duckdb_path=temp_db_file, query_timeout=5.0)

        result = execute_read_query(cfg, "SELECT COUNT(*) FROM users")

        assert result["rows"] == [(3,)]

    def test_slow_query_triggers_timeout_with_chained_error(
        self, temp_db_file: Path
    ) -> None:
        """Queries exceeding query_timeout are interrupted and raise chained error."""
        cfg = ServerConfig(duckdb_path=temp_db_file, query_timeout=0.05)

        with pytest.raises(QueryExecutionError, match="timed out") as exc_info:
            execute_read_query(
                cfg,
                "SELECT COUNT(*) FROM range(10000000) a, range(10000000) b",
            )

        assert isinstance(exc_info.value, DuckDbMcpError)
        assert exc_info.value.__cause__ is not None

        # Verify subsequent fast queries continue to work cleanly after a timeout.
        follow_up = execute_read_query(
            ServerConfig(duckdb_path=temp_db_file, query_timeout=5.0),
            "SELECT COUNT(*) FROM users",
        )
        assert follow_up["rows"] == [(3,)]
