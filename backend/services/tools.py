"""Read-only study tools. The session supplies the book, never the model."""
import os
import sqlite3
from contextlib import closing
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .retriever import search_document, advanced_search, search_lock
from .settings import MODEL, REVISION, SIZE, OVERLAP


class Args(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class Search(Args):
    question: str = Field(min_length=1, max_length=2000)


class Page(Args):
    page: int = Field(ge=1)


class Compare(Args):
    first_page: int = Field(ge=1)
    second_page: int = Field(ge=1)

    @model_validator(mode="after")
    def distinct(self):
        if self.first_page == self.second_page:
            raise ValueError("Choose two different PDF pages.")
        return self


class Passage(BaseModel):
    document_id: str
    chunk_id: str
    page_number: int
    text: str
    score: float | None = None


class Result(BaseModel):
    name: str
    outcome: Literal["ok","empty","invalid_arguments","out_of_bounds","unknown_tool",
                     "duplicate","timeout","unavailable","limit"]
    passages: list[Passage] = Field(default_factory=list)
    duration_ms: float = 0


TOOLS = {
    "search_document": (Search, "Search the selected PDF for relevant passages by topic."),
    "retrieve_page": (Page, "Read one specific PDF page, numbered from 1 including the cover."),
    "compare_sections": (Compare, "Read two different PDF pages together for a cited comparison."),
}


def declarations():
    return [dict(name=name, description=desc, parametersJsonSchema=model.model_json_schema())
            for name,(model,desc) in TOOLS.items()]


def page_count(path, doc):
    if not path.exists():
        return 0
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as db:
        return db.execute("SELECT COUNT(*) FROM pages WHERE document_id=?", (doc,)).fetchone()[0]


def execute(path, doc, name, args):
    if name == "search_document":
        search = advanced_search if os.getenv("DIAGRAMAI_SEARCH") == "rewritten" else search_document
        # Tool calls must not create or replace an index. Indexing belongs in Settings.
        with search_lock:
            with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as db:
                if not db.execute("SELECT 1 FROM sqlite_master WHERE name='vector_indexes'").fetchone():
                    return Result(name=name,outcome="unavailable")
                ready = db.execute("""SELECT 1 FROM vector_indexes WHERE document_id=?
                    AND model=? AND revision=? AND size=? AND overlap=?""",
                    (doc,MODEL,REVISION,SIZE,OVERLAP)).fetchone()
                if not ready:
                    return Result(name=name,outcome="unavailable")
            data = search(path, doc, args.question)
        rows = data["passages"] if data["accepted"] else []
    else:
        numbers = [args.page] if isinstance(args, Page) else [args.first_page,args.second_page]
        rows = []
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as db:
            for n in numbers:
                found = db.execute("SELECT text FROM pages WHERE document_id=? AND page_number=?",
                                   (doc,n)).fetchone()
                if not found:
                    return Result(name=name,outcome="out_of_bounds")
                if not found[0].strip():
                    return Result(name=name,outcome="empty")
                rows.append(dict(document_id=doc,chunk_id=f"{doc}:page:{n}",page_number=n,
                                 text=found[0][:8000]))
    return Result(name=name,outcome="ok" if rows else "empty",passages=rows)
