from pathlib import Path

import duckdb
import pytest

from duckdb_ro_mcp.config import ServerConfig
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


def test_missing_database_raises_database_not_found_error() -> None:
    """Test that missing database path raises DatabaseNotFoundError."""
    from duckdb_ro_mcp.db import execute_read_query

    config = ServerConfig(duckdb_path=Path("/nonexistent/path/to/db.duckdb"))

    with pytest.raises(DatabaseNotFoundError) as exc_info:
        execute_read_query(config, "SELECT 1")

    assert isinstance(exc_info.value, DuckDbMcpError)


def test_valid_select_returns_expected_rows(config: ServerConfig) -> None:
    """Test that valid SELECT queries return expected rows."""
    from duckdb_ro_mcp.db import execute_read_query

    result = execute_read_query(config, "SELECT * FROM users ORDER BY id")

    assert len(result) == 3
    assert result[0] == (1, "Alice", 30)
    assert result[1] == (2, "Bob", 25)
    assert result[2] == (3, "Charlie", 35)


def test_empty_result_set_returns_empty_list(config: ServerConfig) -> None:
    """Test that queries with no results return empty list."""
    from duckdb_ro_mcp.db import execute_read_query

    result = execute_read_query(config, "SELECT * FROM users WHERE age > 100")

    assert result == []


def test_parameterized_query_binds_safely(config: ServerConfig) -> None:
    """Test that parameterized queries bind parameters safely."""
    from duckdb_ro_mcp.db import execute_read_query

    # Test with list of parameters
    result = execute_read_query(config, "SELECT * FROM users WHERE id = ?", [1])
    assert len(result) == 1
    assert result[0] == (1, "Alice", 30)

    # Test with tuple of parameters
    result = execute_read_query(config, "SELECT * FROM users WHERE name = ?", ("Bob",))
    assert len(result) == 1
    assert result[0] == (2, "Bob", 25)


def test_max_rows_caps_result_set(config: ServerConfig) -> None:
    """Test that max_rows caps or truncates returned rows."""
    from duckdb_ro_mcp.db import execute_read_query

    # Create a database with more rows than max_rows
    db_path = config.duckdb_path.parent / "large_test.db"
    con = duckdb.connect(str(db_path))
    con.execute("CREATE TABLE numbers (id INTEGER)")
    for i in range(100):
        con.execute(f"INSERT INTO numbers VALUES ({i})")
    con.close()

    # Update config to point to large database with max_rows=50
    large_config = ServerConfig(duckdb_path=db_path, max_rows=50)

    result = execute_read_query(large_config, "SELECT * FROM numbers ORDER BY id")

    assert len(result) == 50
    assert result[-1][0] == 49


def test_insert_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that INSERT statements raise ReadOnlyViolationError."""
    from duckdb_ro_mcp.db import execute_read_query

    with pytest.raises(ReadOnlyViolationError) as exc_info:
        execute_read_query(config, "INSERT INTO users VALUES (4, 'Dave', 40)")

    assert isinstance(exc_info.value, DuckDbMcpError)


def test_update_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that UPDATE statements raise ReadOnlyViolationError."""
    from duckdb_ro_mcp.db import execute_read_query

    with pytest.raises(ReadOnlyViolationError):
        execute_read_query(config, "UPDATE users SET age = 31 WHERE id = 1")


def test_delete_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that DELETE statements raise ReadOnlyViolationError."""
    from duckdb_ro_mcp.db import execute_read_query

    with pytest.raises(ReadOnlyViolationError):
        execute_read_query(config, "DELETE FROM users WHERE id = 1")


def test_drop_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that DROP statements raise ReadOnlyViolationError."""
    from duckdb_ro_mcp.db import execute_read_query

    with pytest.raises(ReadOnlyViolationError):
        execute_read_query(config, "DROP TABLE users")


def test_create_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that CREATE statements raise ReadOnlyViolationError."""
    from duckdb_ro_mcp.db import execute_read_query

    with pytest.raises(ReadOnlyViolationError):
        execute_read_query(config, "CREATE TABLE new_table (id INTEGER)")


def test_alter_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that ALTER statements raise ReadOnlyViolationError."""
    from duckdb_ro_mcp.db import execute_read_query

    with pytest.raises(ReadOnlyViolationError):
        execute_read_query(config, "ALTER TABLE users ADD COLUMN email TEXT")


def test_attach_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that ATTACH statements raise ReadOnlyViolationError."""
    from duckdb_ro_mcp.db import execute_read_query

    with pytest.raises(ReadOnlyViolationError):
        execute_read_query(config, "ATTACH DATABASE '/tmp/other.duckdb' AS other")


def test_detach_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that DETACH statements raise ReadOnlyViolationError."""
    from duckdb_ro_mcp.db import execute_read_query

    with pytest.raises(ReadOnlyViolationError):
        execute_read_query(config, "DETACH DATABASE other")


def test_install_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that INSTALL statements raise ReadOnlyViolationError."""
    from duckdb_ro_mcp.db import execute_read_query

    with pytest.raises(ReadOnlyViolationError):
        execute_read_query(config, "INSTALL httpfs")


def test_load_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that LOAD statements raise ReadOnlyViolationError."""
    from duckdb_ro_mcp.db import execute_read_query

    with pytest.raises(ReadOnlyViolationError):
        execute_read_query(config, "LOAD extension")


def test_export_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that EXPORT statements raise ReadOnlyViolationError."""
    from duckdb_ro_mcp.db import execute_read_query

    with pytest.raises(ReadOnlyViolationError):
        execute_read_query(config, "EXPORT TO '/tmp/output.csv' AS CSV")


def test_import_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that IMPORT statements raise ReadOnlyViolationError."""
    from duckdb_ro_mcp.db import execute_read_query

    with pytest.raises(ReadOnlyViolationError):
        execute_read_query(config, "IMPORT FROM '/tmp/input.csv'")


def test_call_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that CALL statements raise ReadOnlyViolationError."""
    from duckdb_ro_mcp.db import execute_read_query

    with pytest.raises(ReadOnlyViolationError):
        execute_read_query(config, "CALL some_function()")


def test_pragma_mutating_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that mutating PRAGMA statements raise ReadOnlyViolationError."""
    from duckdb_ro_mcp.db import execute_read_query

    with pytest.raises(ReadOnlyViolationError):
        execute_read_query(config, "PRAGMA enable_write")


def test_multi_statement_raises_readonly_violation_error(config: ServerConfig) -> None:
    """Test that multi-statement SQL raises ReadOnlyViolationError."""
    from duckdb_ro_mcp.db import execute_read_query

    with pytest.raises(ReadOnlyViolationError):
        execute_read_query(
            config, "SELECT 1; SELECT 2; INSERT INTO users VALUES (4, 'Dave', 40)"
        )


def test_invalid_sql_syntax_raises_query_execution_error(config: ServerConfig) -> None:
    """Test that invalid SQL syntax raises QueryExecutionError."""
    from duckdb_ro_mcp.db import execute_read_query

    with pytest.raises(QueryExecutionError) as exc_info:
        execute_read_query(config, "SELECT * FROM")

    assert isinstance(exc_info.value, DuckDbMcpError)


def test_nonexistent_table_raises_query_execution_error(config: ServerConfig) -> None:
    """Test that queries on nonexistent tables raise QueryExecutionError."""
    from duckdb_ro_mcp.db import execute_read_query

    with pytest.raises(QueryExecutionError):
        execute_read_query(config, "SELECT * FROM nonexistent_table")


def test_nonexistent_column_raises_query_execution_error(config: ServerConfig) -> None:
    """Test that queries on nonexistent columns raise QueryExecutionError."""
    from duckdb_ro_mcp.db import execute_read_query

    with pytest.raises(QueryExecutionError):
        execute_read_query(config, "SELECT nonexistent_column FROM users")


def test_catalog_query_returns_expected_rows(config: ServerConfig) -> None:
    """Test that read-only catalog queries work correctly."""
    from duckdb_ro_mcp.db import execute_read_query

    result = execute_read_query(
        config,
        "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main'",
    )

    # Should return at least the users table
    assert len(result) >= 1
    table_names = [row[0] for row in result]
    assert "users" in table_names
