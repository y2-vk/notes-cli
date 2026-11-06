"""python -m notes add "text" --tag idea
python -m notes search "sqlite index"
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .db import NotesDB

DEFAULT_DB = os.environ.get("NOTES_DB", "notes.db")


def _print_note(note, show_id: bool = True) -> None:
    head = f"#{note.id}  " if show_id else ""
    print(f"{head}{note.body}")
    if note.tags:
        print(f"    {note.tag_line}  ({note.updated_at})")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="notes", description="Notes with full-text search.")
    parser.add_argument("--db", default=DEFAULT_DB, help="database file (default: notes.db)")
    sub = parser.add_subparsers(dest="command", required=True)

    add = sub.add_parser("add", help="add a note")
    add.add_argument("text")
    add.add_argument("-t", "--tag", action="append", default=[], help="tag, repeatable or comma separated")

    search = sub.add_parser("search", help="full-text search")
    search.add_argument("query")
    search.add_argument("-n", "--limit", type=int, default=10)

    listing = sub.add_parser("list", help="recent notes")
    listing.add_argument("-n", "--limit", type=int, default=20)
    listing.add_argument("-t", "--tag")

    show = sub.add_parser("show", help="print one note")
    show.add_argument("id", type=int)

    edit = sub.add_parser("edit", help="replace a note's text or tags")
    edit.add_argument("id", type=int)
    edit.add_argument("--text")
    edit.add_argument("-t", "--tag", action="append")

    rm = sub.add_parser("rm", help="delete a note")
    rm.add_argument("id", type=int)

    sub.add_parser("tags", help="list tags with counts")

    export = sub.add_parser("export", help="dump every note")
    export.add_argument("-f", "--format", choices=["json", "md"], default="json")
    export.add_argument("-o", "--out", type=Path)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    db = NotesDB(args.db)

    try:
        if args.command == "add":
            note = db.add(args.text, args.tag)
            print(f"added note #{note.id}")

        elif args.command == "search":
            hits = db.search(args.query, args.limit)
            if not hits:
                print("no matches")
                return 0
            for hit in hits:
                print(f"#{hit.note.id}  {hit.snippet}")
                if hit.note.tags:
                    print(f"    {hit.note.tag_line}")

        elif args.command == "list":
            notes = db.list(args.limit, args.tag)
            if not notes:
                print("no notes yet")
                return 0
            for note in notes:
                _print_note(note)

        elif args.command == "show":
            note = db.get(args.id)
            if note is None:
                print(f"no note #{args.id}", file=sys.stderr)
                return 1
            print(note.body)
            print(f"tags: {note.tag_line or '-'}")
            print(f"created {note.created_at}, updated {note.updated_at}")

        elif args.command == "edit":
            if args.text is None and not args.tag:
                parser.error("give --text and/or --tag")
            note = db.update(args.id, args.text, args.tag)
            if note is None:
                print(f"no note #{args.id}", file=sys.stderr)
                return 1
            print(f"updated note #{note.id}")

        elif args.command == "rm":
            if not db.delete(args.id):
                print(f"no note #{args.id}", file=sys.stderr)
                return 1
            print(f"deleted note #{args.id}")

        elif args.command == "tags":
            rows = db.tags()
            if not rows:
                print("no tags yet")
                return 0
            for tag, count in rows:
                print(f"{count:>3}  #{tag}")

        elif args.command == "export":
            notes = db.list(limit=10_000)
            if args.format == "json":
                body = json.dumps(
                    [
                        {"id": n.id, "body": n.body, "tags": n.tags,
                         "created_at": n.created_at, "updated_at": n.updated_at}
                        for n in notes
                    ],
                    indent=2,
                )
            else:
                body = "\n\n".join(
                    f"## Note {n.id}\n\n{n.body}\n\n{n.tag_line}".rstrip() for n in notes
                ) + "\n"
            if args.out:
                args.out.parent.mkdir(parents=True, exist_ok=True)
                args.out.write_text(body, encoding="utf-8")
                print(f"wrote {len(notes)} note(s) to {args.out}")
            else:
                print(body)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
