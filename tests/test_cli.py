from __future__ import annotations

from pathlib import Path

import duckdb
import pytest

from duckdb_ro_mcp.cli import main, parse_args


def test_parse_args_parses_duckdb_path_and_max_rows() -> None:
    """Test that parse_args correctly parses --duckdb-path and --max-rows."""
    args = parse_args(["--duckdb-path", "/tmp/test.duckdb", "--max-rows", "500"])

    assert args.duckdb_path == Path("/tmp/test.duckdb")
    assert args.max_rows == 500


def test_parse_args_uses_default_max_rows() -> None:
    """Test that parse_args uses default max_rows of 1000 when not specified."""
    args = parse_args(["--duckdb-path", "/tmp/test.duckdb"])

    assert args.max_rows == 1000


def test_parse_args_missing_duckdb_path_raises_system_exit() -> None:
    """Test that missing --duckdb-path raises SystemExit."""
    with pytest.raises(SystemExit) as exc_info:
        parse_args([])

    assert exc_info.value.code == 1


def test_parse_args_non_positive_max_rows_raises_system_exit() -> None:
    """Test that non-positive max-rows raises SystemExit."""
    for value in ["0", "-1"]:
        with pytest.raises(SystemExit) as exc_info:
            parse_args(["--duckdb-path", "/tmp/test.duckdb", "--max-rows", value])

        assert exc_info.value.code == 1


def test_parse_args_non_integer_max_rows_raises_system_exit() -> None:
    """Test that non-integer max-rows raises SystemExit."""
    for value in ["abc", "1.5"]:
        with pytest.raises(SystemExit) as exc_info:
            parse_args(["--duckdb-path", "/tmp/test.duckdb", "--max-rows", value])

        assert exc_info.value.code == 1


def test_parse_args_unknown_flag_raises_system_exit() -> None:
    """Test that unknown flags raise SystemExit."""
    with pytest.raises(SystemExit) as exc_info:
        parse_args(["--unknown-flag"])

    assert exc_info.value.code == 1


class TestMain:
    """Test main function behavior with real paths and error conditions."""

    def test_main_success_with_valid_database(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Test that main exits successfully with a valid database file."""
        db_file = tmp_path / "test.duckdb"
        conn = duckdb.connect(str(db_file))
        conn.execute("CREATE TABLE test (id INTEGER, name TEXT)")
        conn.execute("INSERT INTO test VALUES (1, 'alice'), (2, 'bob')")
        conn.close()

        result = main(["--duckdb-path", str(db_file)])

        assert result == 0
        captured = capsys.readouterr()
        assert captured.err == ""

    def test_main_missing_database_exits_with_error(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Test that main exits with error when database file is missing."""
        db_file = tmp_path / "nonexistent.duckdb"

        result = main(["--duckdb-path", str(db_file)])

        assert result != 0
        captured = capsys.readouterr()
        assert "Database not found" in captured.err

    def test_main_non_integer_max_rows_exits_with_error(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Test that main exits with error on non-integer max-rows."""
        db_file = tmp_path / "test.duckdb"
        db_file.touch()

        result = main(["--duckdb-path", str(db_file), "--max-rows", "abc"])

        assert result != 0
        captured = capsys.readouterr()
        assert "Invalid max-rows" in captured.err

    def test_main_zero_max_rows_exits_with_error(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Test that main exits with error on zero max-rows."""
        db_file = tmp_path / "test.duckdb"
        db_file.touch()

        result = main(["--duckdb-path", str(db_file), "--max-rows", "0"])

        assert result != 0
        captured = capsys.readouterr()
        assert "Invalid max-rows" in captured.err

    def test_main_negative_max_rows_exits_with_error(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Test that main exits with error on negative max-rows."""
        db_file = tmp_path / "test.duckdb"
        db_file.touch()

        result = main(["--duckdb-path", str(db_file), "--max-rows", "-1"])

        assert result != 0
        captured = capsys.readouterr()
        assert "Invalid max-rows" in captured.err

    def test_main_missing_duckdb_path_exits_with_error(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Test that main exits with error when --duckdb-path is missing."""
        result = main([])

        assert result != 0
        captured = capsys.readouterr()
        assert "Missing required" in captured.err

    def test_main_unknown_flag_exits_with_error(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Test that main exits with error on unknown flags."""
        db_file = tmp_path / "test.duckdb"
        db_file.touch()

        result = main(["--duckdb-path", str(db_file), "--unknown-flag"])

        assert result != 0
        captured = capsys.readouterr()
        assert "--unknown-flag" in captured.err


class TestEntrypoint:
    """Test CLI entrypoint configuration."""

    def test_entrypoint_exists_in_pyproject_toml(self) -> None:
        """Test that the entrypoint is defined in pyproject.toml."""
        import tomllib
        from pathlib import Path

        pyproject = Path("pyproject.toml")
        with open(pyproject, "rb") as f:
            data = tomllib.load(f)

        assert "project" in data
        assert "scripts" in data["project"]
        assert "duckdb-ro-mcp" in data["project"]["scripts"]
        assert data["project"]["scripts"]["duckdb-ro-mcp"] == "duckdb_ro_mcp.cli:main"
