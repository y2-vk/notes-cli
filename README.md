# notes-cli

Notes in a SQLite file, with real full-text search: SQLite FTS5 with the Porter tokenizer, so `indexes` finds `index` and results come back ranked with the matching words highlighted.

One Python file of SQL, one of commands, no dependencies outside the standard library.

## Commands

```bash
notes add "Retries should honour Retry-After" -t backend,http
notes search "retry"                 # ranked, with [highlights]
notes list -n 10 -t idea             # recent notes, optionally by tag
notes show 3
notes edit 3 --text "new wording"    # or --tag work,idea
notes rm 3
notes tags                           # tag counts
notes export -f json -o notes.json   # or -f md
```

`--db FILE` (or `NOTES_DB`) picks the database; the default is `notes.db` in the working directory. The schema is created on first use.

## Sample session

```
$ python -m notes add "Retries should honour Retry-After instead of guessing at a backoff" -t backend,http
added note #1

$ python -m notes search retry
#1  [Retries] should honour [Retry]-After instead of guessing at a backoff
    #backend #http

$ python -m notes search index
#2  SQLite FTS5 with the porter tokenizer stems words, so '[indexes]' matches '[index]'
    #db #sqlite

$ python -m notes tags
  1  #backend
  1  #db
  1  #errand
  1  #home
  1  #http
  1  #idea
  1  #sqlite
```

## How the search works

`notes` is a normal table; `notes_fts` is an FTS5 index over the body with `content='notes'`, so the text is not stored twice. Three triggers keep the index in step on insert, update and delete, which is why editing a note stops the old wording from matching and deleting a note removes it from results. Queries use `bm25()` for ranking and `snippet()` for the highlighted extract.

Tags are stored space-separated on the row, normalised to lower case and de-duplicated on the way in; `list -t` matches whole tags, so `#work` does not match `#workshop`.

## Tests

```bash
python -m pytest
```

```
$ python -m pytest
.................                                                        [100%]
17 passed in 1.78s
```

Covered: add/get, blank-note rejection, tag normalisation, stemming (`indexes` -> `index`), snippet highlighting, ranking order, the index staying correct after an edit and after a delete, tag filtering and counts, newest-first listing, and the CLI's exit codes for missing notes, bad input and empty search results.

## Files

```
notes/db.py    schema, triggers, queries (NotesDB)
notes/cli.py   argparse subcommands and output formatting
tests/         database and CLI suites
```

## Licence

MIT. See [LICENSE](LICENSE).

---

Part of my portfolio: **[7ussein-hup.github.io](https://7ussein-hup.github.io)** · all projects and their code on [GitHub](https://github.com/7ussein-hup).
