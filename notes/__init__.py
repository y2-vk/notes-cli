"""notes-cli - a note tool with real full-text search."""

from .db import Note, NotesDB

__version__ = "1.0.0"
__all__ = ["Note", "NotesDB", "__version__"]
