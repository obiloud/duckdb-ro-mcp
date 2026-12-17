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
    """Create a temporary DuckDB database with sample data."""
    db_path = tmp_path / "test.duckdb"
    con = duckdb.connect(str(db_path))
    con.execute(
        """
        CREATE TABLE users (
            id INTEGER PRIMARY KEY,
            name VARCHAR(100),
            email VARCHAR(255),
            created_at TIMESTAMP
        )
        """
    )
    con.execute(
        "INSERT INTO users VALUES (1, 'Alice', 'alice@example.com', '2024-01-01')"
    )
    con.execute("INSERT INTO users VALUES (2, 'Bob', 'bob@example.com', '2024-01-02')")
    con.execute(
        """
        CREATE TABLE products (
            id INTEGER PRIMARY KEY,
            name VARCHAR(100),
            price DECIMAL(10, 2)
        )
        """
    )
    con.execute("INSERT INTO products VALUES (1, 'Widget', 9.99)")
    con.execute("INSERT INTO products VALUES (2, 'Gadget', 19.99)")
    con.close()
    return db_path


@pytest.fixture
def config(temp_db_file: Path) -> ServerConfig:
    """Create a valid server configuration."""
    return ServerConfig(duckdb_path=temp_db_file, max_rows=100)


@pytest.fixture
def invalid_config(tmp_path: Path) -> ServerConfig:
    """Create a configuration with non-existent database path."""
    return ServerConfig(duckdb_path=tmp_path / "nonexistent.duckdb", max_rows=100)


class TestServerInitialization:
    """Test server initialization scenarios."""

    def test_server_creation_with_valid_config(self, config: ServerConfig) -> None:
        """Server should be creatable with valid configuration."""
        from duckdb_ro_mcp.server import create_server

        server = create_server(config)
        assert server is not None

    def test_missing_database_raises_database_not_found_error(
        self, invalid_config: ServerConfig
    ) -> None:
        """Server creation should raise DatabaseNotFoundError for missing database."""
        from duckdb_ro_mcp.server import create_server

        with pytest.raises(DatabaseNotFoundError) as exc_info:
            create_server(invalid_config)

        assert isinstance(exc_info.value, DuckDbMcpError)
        assert "nonexistent.duckdb" in str(exc_info.value)


class TestReadOnlyQueryTool:
    """Test read-only query execution."""

    def test_select_query_returns_expected_rows(self, config: ServerConfig) -> None:
        """SELECT queries should return expected results."""
        from duckdb_ro_mcp.server import create_server

        server = create_server(config)
        result = server.run_query("SELECT * FROM users")
        assert len(result) == 2
        assert result[0]["name"] == "Alice"
        assert result[1]["name"] == "Bob"

    def test_empty_result_set_returns_empty_list(self, config: ServerConfig) -> None:
        """Queries with no matching rows should return empty list."""
        from duckdb_ro_mcp.server import create_server

        server = create_server(config)
        result = server.run_query("SELECT * FROM users WHERE id = 999")
        assert result == []

    def test_max_rows_enforcement(self, config: ServerConfig) -> None:
        """Results should be capped at max_rows limit."""
        from duckdb_ro_mcp.server import create_server

        # Create a table with more rows than max_rows using direct duckdb connection
        con = duckdb.connect(str(config.duckdb_path))
        con.execute("CREATE TABLE large_table (id INTEGER)")
        for i in range(105):
            con.execute(f"INSERT INTO large_table VALUES ({i})")
        con.close()

        # Create a config with max_rows smaller than inserted row count
        limited_config = ServerConfig(duckdb_path=config.duckdb_path, max_rows=50)
        server = create_server(limited_config)

        result = server.run_query("SELECT * FROM large_table")
        assert len(result) == 50

    def test_parameterized_query_binds_safely(self, config: ServerConfig) -> None:
        """Parameterized queries should bind values safely."""
        from duckdb_ro_mcp.server import create_server

        server = create_server(config)
        result = server.run_query("SELECT * FROM users WHERE name = ?", ["Alice"])
        assert len(result) == 1
        assert result[0]["name"] == "Alice"


class TestReadOnlyViolationHandling:
    """Test rejection of write/mutating operations."""

    def test_insert_raises_readonly_violation_error(self, config: ServerConfig) -> None:
        """INSERT queries should raise ReadOnlyViolationError."""
        from duckdb_ro_mcp.server import create_server

        server = create_server(config)
        with pytest.raises(ReadOnlyViolationError) as exc_info:
            server.run_query(
                "INSERT INTO users VALUES (3, 'Charlie', 'charlie@example.com', NULL)"
            )

        assert isinstance(exc_info.value, DuckDbMcpError)
        assert (
            "read-only" in str(exc_info.value).lower()
            or "insert" in str(exc_info.value).lower()
        )

    def test_update_raises_readonly_violation_error(self, config: ServerConfig) -> None:
        """UPDATE queries should raise ReadOnlyViolationError."""
        from duckdb_ro_mcp.server import create_server

        server = create_server(config)
        with pytest.raises(ReadOnlyViolationError):
            server.run_query("UPDATE users SET name = 'Alice Updated' WHERE id = 1")

    def test_delete_raises_readonly_violation_error(self, config: ServerConfig) -> None:
        """DELETE queries should raise ReadOnlyViolationError."""
        from duckdb_ro_mcp.server import create_server

        server = create_server(config)
        with pytest.raises(ReadOnlyViolationError):
            server.run_query("DELETE FROM users WHERE id = 1")

    def test_drop_raises_readonly_violation_error(self, config: ServerConfig) -> None:
        """DROP TABLE queries should raise ReadOnlyViolationError."""
        from duckdb_ro_mcp.server import create_server

        server = create_server(config)
        with pytest.raises(ReadOnlyViolationError):
            server.run_query("DROP TABLE users")

    def test_create_raises_readonly_violation_error(self, config: ServerConfig) -> None:
        """CREATE TABLE queries should raise ReadOnlyViolationError."""
        from duckdb_ro_mcp.server import create_server

        server = create_server(config)
        with pytest.raises(ReadOnlyViolationError):
            server.run_query("CREATE TABLE test_table (id INTEGER)")

    def test_alter_raises_readonly_violation_error(self, config: ServerConfig) -> None:
        """ALTER TABLE queries should raise ReadOnlyViolationError."""
        from duckdb_ro_mcp.server import create_server

        server = create_server(config)
        with pytest.raises(ReadOnlyViolationError):
            server.run_query("ALTER TABLE users ADD COLUMN age INTEGER")

    def test_attach_raises_readonly_violation_error(self, config: ServerConfig) -> None:
        """ATTACH DATABASE queries should raise ReadOnlyViolationError."""
        from duckdb_ro_mcp.server import create_server

        server = create_server(config)
        with pytest.raises(ReadOnlyViolationError):
            server.run_query("ATTACH DATABASE ':memory:' AS test_db")

    def test_detach_raises_readonly_violation_error(self, config: ServerConfig) -> None:
        """DETACH DATABASE queries should raise ReadOnlyViolationError."""
        from duckdb_ro_mcp.server import create_server

        server = create_server(config)
        with pytest.raises(ReadOnlyViolationError):
            server.run_query("DETACH DATABASE test_db")

    def test_install_raises_readonly_violation_error(
        self, config: ServerConfig
    ) -> None:
        """INSTALL extension queries should raise ReadOnlyViolationError."""
        from duckdb_ro_mcp.server import create_server

        server = create_server(config)
        with pytest.raises(ReadOnlyViolationError):
            server.run_query("INSTALL json")

    def test_load_raises_readonly_violation_error(self, config: ServerConfig) -> None:
        """LOAD extension queries should raise ReadOnlyViolationError."""
        from duckdb_ro_mcp.server import create_server

        server = create_server(config)
        with pytest.raises(ReadOnlyViolationError):
            server.run_query("LOAD json")

    def test_export_raises_readonly_violation_error(self, config: ServerConfig) -> None:
        """EXPORT queries should raise ReadOnlyViolationError."""
        from duckdb_ro_mcp.server import create_server

        server = create_server(config)
        with pytest.raises(ReadOnlyViolationError):
            server.run_query("EXPORT TO '/tmp/data.csv' AS CSV")

    def test_import_raises_readonly_violation_error(self, config: ServerConfig) -> None:
        """IMPORT queries should raise ReadOnlyViolationError."""
        from duckdb_ro_mcp.server import create_server

        server = create_server(config)
        with pytest.raises(ReadOnlyViolationError):
            server.run_query("IMPORT FROM '/tmp/data.csv'")

    def test_call_raises_readonly_violation_error(self, config: ServerConfig) -> None:
        """CALL stored procedure queries should raise ReadOnlyViolationError."""
        from duckdb_ro_mcp.server import create_server

        server = create_server(config)
        with pytest.raises(ReadOnlyViolationError):
            server.run_query("CALL my_procedure()")

    def test_pragma_mutating_raises_readonly_violation_error(
        self, config: ServerConfig
    ) -> None:
        """PRAGMA mutations should raise ReadOnlyViolationError."""
        from duckdb_ro_mcp.server import create_server

        server = create_server(config)
        with pytest.raises(ReadOnlyViolationError):
            server.run_query("PRAGMA enable_lazy_transactions")

    def test_multi_statement_raises_readonly_violation_error(
        self, config: ServerConfig
    ) -> None:
        """Multi-statement queries should raise ReadOnlyViolationError."""
        from duckdb_ro_mcp.server import create_server

        server = create_server(config)
        with pytest.raises(ReadOnlyViolationError):
            server.run_query("SELECT 1; SELECT 2")


class TestQueryExecutionErrors:
    """Test handling of invalid SQL and missing objects."""

    def test_invalid_sql_syntax_raises_query_execution_error(
        self, config: ServerConfig
    ) -> None:
        """Invalid SQL syntax should raise QueryExecutionError."""
        from duckdb_ro_mcp.server import create_server

        server = create_server(config)
        with pytest.raises(QueryExecutionError) as exc_info:
            server.run_query("SELECT * FROM users WHERE")

        assert isinstance(exc_info.value, DuckDbMcpError)
        assert (
            "syntax" in str(exc_info.value).lower()
            or "error" in str(exc_info.value).lower()
        )

    def test_nonexistent_table_raises_query_execution_error(
        self, config: ServerConfig
    ) -> None:
        """Queries referencing non-existent tables should raise QueryExecutionError."""
        from duckdb_ro_mcp.server import create_server

        server = create_server(config)
        with pytest.raises(QueryExecutionError) as exc_info:
            server.run_query("SELECT * FROM nonexistent_table")

        assert isinstance(exc_info.value, DuckDbMcpError)
        assert (
            "nonexistent" in str(exc_info.value).lower()
            or "table" in str(exc_info.value).lower()
        )

    def test_nonexistent_column_raises_query_execution_error(
        self, config: ServerConfig
    ) -> None:
        """Queries referencing non-existent columns should raise QueryExecutionError."""
        from duckdb_ro_mcp.server import create_server

        server = create_server(config)
        with pytest.raises(QueryExecutionError) as exc_info:
            server.run_query("SELECT nonexistent_column FROM users")

        assert isinstance(exc_info.value, DuckDbMcpError)
        assert (
            "column" in str(exc_info.value).lower()
            or "nonexistent" in str(exc_info.value).lower()
        )


class TestSchemaCatalogInspection:
    """Test schema and catalog inspection tools."""

    def test_list_tables_returns_expected_tables(self, config: ServerConfig) -> None:
        """list_tables should return all tables in the database."""
        from duckdb_ro_mcp.server import create_server

        server = create_server(config)
        tables = server.list_tables()
        assert "users" in tables
        assert "products" in tables
        assert len(tables) == 2

    def test_describe_table_returns_column_info(self, config: ServerConfig) -> None:
        """describe_table should return column names and types for a table."""
        from duckdb_ro_mcp.server import create_server

        server = create_server(config)
        schema = server.describe_table("users")
        assert schema is not None
        assert "id" in schema["columns"]
        assert "name" in schema["columns"]
        assert "email" in schema["columns"]
        assert "created_at" in schema["columns"]

    def test_describe_nonexistent_table_raises_error(
        self, config: ServerConfig
    ) -> None:
        """describe_table for non-existent table should raise QueryExecutionError."""
        from duckdb_ro_mcp.server import create_server

        server = create_server(config)
        with pytest.raises(QueryExecutionError):
            server.describe_table("nonexistent_table")

    def test_list_tables_with_empty_database(self, tmp_path: Path) -> None:
        """list_tables on empty database should return empty list."""
        from duckdb_ro_mcp.config import ServerConfig
        from duckdb_ro_mcp.server import create_server

        db_path = tmp_path / "empty.duckdb"
        con = duckdb.connect(str(db_path))
        con.close()

        config = ServerConfig(duckdb_path=db_path, max_rows=100)
        server = create_server(config)
        tables = server.list_tables()
        assert tables == []

    def test_describe_table_with_empty_database_raises_error(
        self, tmp_path: Path
    ) -> None:
        """describe_table on empty database should raise QueryExecutionError."""
        from duckdb_ro_mcp.config import ServerConfig
        from duckdb_ro_mcp.server import create_server

        db_path = tmp_path / "empty.duckdb"
        con = duckdb.connect(str(db_path))
        con.close()

        config = ServerConfig(duckdb_path=db_path, max_rows=100)
        server = create_server(config)
        with pytest.raises(QueryExecutionError):
            server.describe_table("any_table")
