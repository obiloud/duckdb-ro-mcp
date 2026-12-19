from __future__ import annotations

import asyncio
import json
from pathlib import Path

import duckdb
import pytest
from mcp import ClientSession, StdioServerParameters, types
from mcp.client.stdio import stdio_client


@pytest.fixture
def temp_duckdb(tmp_path: Path) -> Path:
    db_path = tmp_path / "test.duckdb"
    conn = duckdb.connect(str(db_path))
    conn.execute("CREATE TABLE items (id INTEGER, name VARCHAR)")
    conn.execute("INSERT INTO items VALUES (1, 'apple'), (2, 'banana')")
    conn.close()
    return db_path


def test_stdio_e2e_lifecycle_and_queries(temp_duckdb: Path) -> None:
    async def _run() -> None:
        server_params = StdioServerParameters(
            command="uv",
            args=["run", "duckdb-ro-mcp", "--duckdb-path", str(temp_duckdb)],
        )

        async with stdio_client(server_params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()

                tools_res = await session.list_tools()
                tool_names = {t.name for t in tools_res.tools}
                assert "duckdb_read_query" in tool_names
                assert "duckdb_list_tables" in tool_names
                assert "duckdb_describe_table" in tool_names

                # Bounded SELECT query
                result = await session.call_tool(
                    "duckdb_read_query",
                    arguments={"sql": "SELECT * FROM items ORDER BY id"},
                )
                assert not result.isError
                content = result.content[0]
                assert isinstance(content, types.TextContent)
                content_text = content.text
                data = json.loads(content_text)
                assert data["rows"] == [[1, "apple"], [2, "banana"]]
                assert data["truncated"] is False

                # Write/DDL rejection (INSERT)
                write_res = await session.call_tool(
                    "duckdb_read_query",
                    arguments={
                        "sql": "INSERT INTO items VALUES (3, 'cherry')"},
                )
                assert write_res.isError
                write_content = write_res.content[0]
                assert isinstance(write_content, types.TextContent)
                err_text = write_content.text
                assert "READ_ONLY_VIOLATION" in err_text or "write" in err_text.lower()

                # Timeout / guardrail & post-timeout recovery
                # (subsequent SELECT succeeds)
                slow_sql = (
                    "SELECT COUNT(*) FROM range(100000000) t1, "
                    "range(100000000) t2"
                )
                slow_res = await session.call_tool(
                    "duckdb_read_query",
                    arguments={"sql": slow_sql},
                )
                assert slow_res.isError

                # Verify connection recovery with subsequent valid SELECT
                recovery_res = await session.call_tool(
                    "duckdb_read_query",
                    arguments={"sql": "SELECT COUNT(*) FROM items"},
                )
                assert not recovery_res.isError
                rec_content = recovery_res.content[0]
                assert isinstance(rec_content, types.TextContent)
                rec_data = json.loads(rec_content.text)
                assert rec_data["rows"] == [[2]]

    asyncio.run(_run())
