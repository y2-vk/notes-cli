import pytest

from notes.db import NotesDB, normalise_tags


@pytest.fixture()
def db(tmp_path):
    return NotesDB(tmp_path / "notes.db")


def test_add_and_get(db):
    note = db.add("  Remember the milk  ", ["home", "errand"])
    assert note.id == 1
    assert note.body == "Remember the milk"
    assert note.tags == ["home", "errand"]
    assert db.get(note.id).body == "Remember the milk"


def test_blank_note_is_refused(db):
    with pytest.raises(ValueError):
        db.add("   ")
    assert db.count() == 0


def test_tag_normalisation():
    assert normalise_tags("Work, Ideas") == ["work", "ideas"]
    assert normalise_tags(["#Work", "work", "home"]) == ["work", "home"]
    assert normalise_tags(None) == []


def test_search_finds_words_and_stems_them(db):
    db.add("The SQLite index needs a vacuum now and then", ["db"])
    db.add("Baking sourdough takes patience")

    hits = db.search("index")
    assert len(hits) == 1
    assert "index" in hits[0].snippet

    # porter stemming: "indexes" still matches "index"
    assert len(db.search("indexes")) == 1


def test_search_highlights_the_match(db):
    db.add("Retries with exponential backoff and jitter")
    hit = db.search("backoff")[0]
    assert "[backoff]" in hit.snippet


def test_search_is_empty_for_blank_or_unknown(db):
    db.add("something")
    assert db.search("") == []
    assert db.search("nonexistentword") == []


def test_search_ranks_better_matches_first(db):
    db.add("deploy the app")
    db.add("deploy deploy deploy the app on friday, deploy again")
    hits = db.search("deploy")
    assert len(hits) == 2
    assert hits[0].note.id == 2


def test_edit_updates_the_index(db):
    note = db.add("first draft about caching")
    db.update(note.id, body="second draft about indexes")

    assert db.search("caching") == []
    assert len(db.search("indexes")) == 1


def test_delete_removes_it_from_the_index(db):
    note = db.add("temporary thought about queues")
    assert db.delete(note.id) is True
    assert db.search("queues") == []
    assert db.delete(note.id) is False


def test_tag_filter_and_counts(db):
    db.add("one", ["work"])
    db.add("two", ["work", "urgent"])
    db.add("three", ["home"])

    assert [note.body for note in db.list(tag="work")] == ["two", "one"]
    assert db.tags() == [("work", 2), ("home", 1), ("urgent", 1)]


def test_list_is_newest_first_and_limited(db):
    for index in range(5):
        db.add(f"note {index}")
    recent = db.list(limit=2)
    assert [note.body for note in recent] == ["note 4", "note 3"]


def test_update_tags_only(db):
    note = db.add("text", ["old"])
    updated = db.update(note.id, tags=["new", "extra"])
    assert updated.body == "text"
    assert updated.tags == ["new", "extra"]
    assert db.update(999, body="x") is None
