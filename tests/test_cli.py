import json
from pathlib import Path

import pytest

from notes.cli import main


@pytest.fixture()
def db_path(tmp_path) -> str:
    return str(tmp_path / "notes.db")


def run(db_path, *args, capsys=None):
    code = main(["--db", db_path, *args])
    return code, (capsys.readouterr() if capsys else None)


def test_add_list_show_and_search(db_path, capsys):
    assert run(db_path, "add", "Buy more coffee beans", "-t", "home,errand")[0] == 0
    assert run(db_path, "add", "Rewrite the retry logic")[0] == 0
    capsys.readouterr()

    code, captured = run(db_path, "list", capsys=capsys)
    assert code == 0
    assert "Buy more coffee beans" in captured.out
    assert "#home #errand" in captured.out

    code, captured = run(db_path, "search", "retry", capsys=capsys)
    assert code == 0
    assert "[retry]" in captured.out

    code, captured = run(db_path, "show", "1", capsys=capsys)
    assert "Buy more coffee beans" in captured.out
    assert "tags: #home #errand" in captured.out


def test_edit_delete_and_missing_ids(db_path, capsys):
    run(db_path, "add", "first version")
    capsys.readouterr()

    assert run(db_path, "edit", "1", "--text", "second version")[0] == 0
    assert run(db_path, "rm", "1")[0] == 0
    assert run(db_path, "show", "1")[0] == 1
    assert run(db_path, "rm", "1")[0] == 1
    assert "no note #1" in capsys.readouterr().err


def test_blank_note_reports_an_error(db_path, capsys):
    code = main(["--db", db_path, "add", "   "])
    assert code == 1
    assert "needs some text" in capsys.readouterr().err


def test_tags_and_empty_search(db_path, capsys):
    run(db_path, "add", "one", "-t", "work")
    run(db_path, "add", "two", "-t", "work")
    capsys.readouterr()

    code, captured = run(db_path, "tags", capsys=capsys)
    assert "2  #work" in captured.out

    code, captured = run(db_path, "search", "nothingmatchesthis", capsys=capsys)
    assert "no matches" in captured.out


def test_export_json_and_markdown(db_path, tmp_path, capsys):
    run(db_path, "add", "exported note", "-t", "idea")
    capsys.readouterr()

    out = tmp_path / "export.json"
    assert run(db_path, "export", "-o", str(out))[0] == 0
    payload = json.loads(out.read_text())
    assert payload[0]["body"] == "exported note"
    assert payload[0]["tags"] == ["idea"]

    md = tmp_path / "export.md"
    assert run(db_path, "export", "-f", "md", "-o", str(md))[0] == 0
    assert md.read_text().startswith("## Note 1")
