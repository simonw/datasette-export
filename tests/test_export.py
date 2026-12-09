from datasette.cli import cli
from click.testing import CliRunner
from contextlib import closing
import json
import pathlib
import pytest
import sqlite3


def test_plugin_is_installed(tmp_path):
    runner = CliRunner()
    with runner.isolated_filesystem(temp_dir=tmp_path) as td:
        # Create a minimal database file
        conn = sqlite3.connect("data.db")
        conn.execute("create table t (x)")
        conn.execute("insert into t (x) values (1)")
        conn.close()
        result = runner.invoke(cli, ["export", "data.db", "--path", "/.json"])
        assert result.exit_code == 0, result.output
        files = list(pathlib.Path(td).glob("export/**/*"))
        relative_paths = [
            str(f.relative_to(pathlib.Path(td) / "export")) for f in files
        ]
        assert relative_paths == ["index.json"]


def test_crossdb_sql_exports_selected_rows(tmp_path):
    books = tmp_path / "books.db"
    reading = tmp_path / "reading.db"
    with closing(sqlite3.connect(books)) as conn:
        conn.executescript("""
            create table titles (id integer primary key, title text);
            insert into titles values (1, 'One'), (2, 'Two'), (3, 'Three');
        """)
    with closing(sqlite3.connect(reading)) as conn:
        conn.executescript("""
            create table picks (book_id integer);
            insert into picks values (1), (3);
        """)

    output = tmp_path / "export"
    result = CliRunner().invoke(
        cli,
        [
            "export",
            str(books),
            str(reading),
            "--crossdb",
            "--sql",
            "select '/books/titles/' || book_id || '.json' from reading.picks",
            "--output",
            str(output),
        ],
    )
    assert result.exit_code == 0, result.output
    exported = {
        path.name: json.loads(path.read_text())["rows"]
        for path in (output / "books" / "titles").iterdir()
    }
    assert exported == {"1.json": [[1, "One"]], "3.json": [[3, "Three"]]}
