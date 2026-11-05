"""SQLite storage with an FTS5 index kept in sync by triggers."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Sequence

SCHEMA = """
CREATE TABLE IF NOT EXISTS notes (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    body       TEXT NOT NULL,
    tags       TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE VIRTUAL TABLE IF NOT EXISTS notes_fts USING fts5(
    body,
    content='notes',
    content_rowid='id',
    tokenize='porter'
);

CREATE TRIGGER IF NOT EXISTS notes_ai AFTER INSERT ON notes BEGIN
    INSERT INTO notes_fts (rowid, body) VALUES (new.id, new.body);
END;

CREATE TRIGGER IF NOT EXISTS notes_ad AFTER DELETE ON notes BEGIN
    INSERT INTO notes_fts (notes_fts, rowid, body) VALUES ('delete', old.id, old.body);
END;

CREATE TRIGGER IF NOT EXISTS notes_au AFTER UPDATE ON notes BEGIN
    INSERT INTO notes_fts (notes_fts, rowid, body) VALUES ('delete', old.id, old.body);
    INSERT INTO notes_fts (rowid, body) VALUES (new.id, new.body);
END;
"""


@dataclass
class Note:
    id: int
    body: str
    tags: List[str]
    created_at: str
    updated_at: str

    @property
    def tag_line(self) -> str:
        return " ".join(f"#{tag}" for tag in self.tags)


@dataclass
class Hit:
    note: Note
    snippet: str
    score: float


def normalise_tags(tags: Sequence[str] | str | None) -> List[str]:
    if tags is None:
        return []
    if isinstance(tags, str):
        parts = tags.replace(",", " ").split()
    else:
        parts = [piece for tag in tags for piece in tag.replace(",", " ").split()]
    seen: List[str] = []
    for tag in parts:
        clean = tag.strip().lstrip("#").lower()
        if clean and clean not in seen:
            seen.append(clean)
    return seen


class NotesDB:
    def __init__(self, path: str | Path = "notes.db") -> None:
        self.path = str(path)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    # -- writes ---------------------------------------------------------
    def add(self, body: str, tags: Sequence[str] | str | None = None) -> Note:
        text = (body or "").strip()
        if not text:
            raise ValueError("a note needs some text")
        cursor = self.conn.execute(
            "INSERT INTO notes (body, tags) VALUES (?, ?)",
            (text, " ".join(normalise_tags(tags))),
        )
        self.conn.commit()
        return self.get(cursor.lastrowid)  # type: ignore[return-value]

    def update(self, note_id: int, body: Optional[str] = None, tags: Optional[Sequence[str] | str] = None) -> Optional[Note]:
        note = self.get(note_id)
        if note is None:
            return None
        new_body = note.body if body is None else (body or "").strip()
        if not new_body:
            raise ValueError("a note needs some text")
        new_tags = note.tags if tags is None else normalise_tags(tags)
        self.conn.execute(
            "UPDATE notes SET body = ?, tags = ?, updated_at = datetime('now') WHERE id = ?",
            (new_body, " ".join(new_tags), note_id),
        )
        self.conn.commit()
        return self.get(note_id)

    def delete(self, note_id: int) -> bool:
        cursor = self.conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
        self.conn.commit()
        return cursor.rowcount > 0

    # -- reads ----------------------------------------------------------
    def get(self, note_id: int) -> Optional[Note]:
        row = self.conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
        return _note(row) if row else None

    def list(self, limit: int = 20, tag: Optional[str] = None) -> List[Note]:
        if tag:
            rows = self.conn.execute(
                "SELECT * FROM notes WHERE ' ' || tags || ' ' LIKE ? ORDER BY id DESC LIMIT ?",
                (f"% {normalise_tags([tag])[0] if normalise_tags([tag]) else tag} %", limit),
            ).fetchall()
        else:
            rows = self.conn.execute("SELECT * FROM notes ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [_note(row) for row in rows]

    def search(self, query: str, limit: int = 10) -> List[Hit]:
        """Full-text search with a highlighted snippet and a relevance score."""
        clean = (query or "").strip()
        if not clean:
            return []
        rows = self.conn.execute(
            "SELECT notes.*, snippet(notes_fts, 0, '[', ']', '…', 12) AS snippet,"
            " bm25(notes_fts) AS score"
            " FROM notes_fts JOIN notes ON notes.id = notes_fts.rowid"
            " WHERE notes_fts MATCH ? ORDER BY score LIMIT ?",
            (clean, limit),
        ).fetchall()
        return [Hit(note=_note(row), snippet=row["snippet"], score=row["score"]) for row in rows]

    def tags(self) -> List[tuple[str, int]]:
        counts: dict[str, int] = {}
        for row in self.conn.execute("SELECT tags FROM notes").fetchall():
            for tag in row["tags"].split():
                counts[tag] = counts.get(tag, 0) + 1
        return sorted(counts.items(), key=lambda item: (-item[1], item[0]))

    def count(self) -> int:
        return self.conn.execute("SELECT count(*) FROM notes").fetchone()[0]


def _note(row: sqlite3.Row) -> Note:
    return Note(
        id=row["id"],
        body=row["body"],
        tags=row["tags"].split() if row["tags"] else [],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )
