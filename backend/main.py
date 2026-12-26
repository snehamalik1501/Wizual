import os
import secrets
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse

from pydantic import BaseModel, Field, ConfigDict

from .services.retriever import ModelUnavailable, search_document, advanced_search
from .routes.documents import documents_router
from .services import agent
from .database import save_document
from .services.pdf_processor import extract_pages

MAX_BYTES = 25 * 1024 * 1024
DB_PATH = Path.home() / ".diagramai" / "documents.sqlite3"
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

app.include_router(documents_router(lambda: DB_PATH))
app.include_router(agent.router(lambda: DB_PATH))


@app.middleware("http")
async def authorize(request: Request, call_next):
    token = os.getenv("DIAGRAMAI_TOKEN")
    if not token:
        return JSONResponse({"detail": "Set DIAGRAMAI_TOKEN first."}, 503)
    auth = request.headers.get("authorization", "")
    if not secrets.compare_digest(auth.encode(), f"Bearer {token}".encode()):
        return JSONResponse({"detail": "Invalid or missing token."}, 401)
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdecimal() or request.headers.get("transfer-encoding"):
            return JSONResponse({"detail": "Content-Length required."}, 411)
        if len(length) > 10 or int(length) > MAX_BYTES + 65536:
            return JSONResponse({"detail": "PDF limit is 25 MiB."}, 413)
    return await call_next(request)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/documents/upload", status_code=201)
def upload(file: UploadFile):
    name = Path(file.filename or "").name
    if not name.lower().endswith(".pdf") or file.content_type != "application/pdf":
        raise HTTPException(415, "Choose a PDF file (application/pdf).")
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "PDF limit is 25 MiB.")
    try:
        pages = extract_pages(data)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    flagged = [n for n, text in enumerate(pages, 1) if not text]
    return {
        "document_id": save_document(DB_PATH, name, pages),
        "name": name,
        "page_count": len(pages),
        "needs_ocr": flagged,
        "warnings": ["Pages without text may be blank or need OCR."] if flagged else [],
    }

class PriorTurn(BaseModel):
    question: str = Field(max_length=2000)
    answer: str = Field(max_length=2000)


class Search(BaseModel):
    previous: PriorTurn | None = None
    original: str | None = Field(default=None, min_length=1, max_length=2000)
    model_config = ConfigDict(str_strip_whitespace=True)
    document_id: str = Field(pattern="^[a-f0-9]{32}$")
    question: str = Field(min_length=1, max_length=2000)


@app.post("/retrieve")
def search(query: Search):
    try:
        if os.getenv("DIAGRAMAI_SEARCH") == "rewritten":
            history = [query.previous.model_dump()] if query.previous else []
            return advanced_search(DB_PATH, query.document_id, query.original or query.question, history)
        return search_document(DB_PATH, query.document_id, query.question)
    except LookupError as exc:
        raise HTTPException(404, "Document not found.") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except ModelUnavailable as exc:
        raise HTTPException(503, "MiniLM unavailable. Check the model download.",
                            headers={"X-DiagramAI-Error": "model_unavailable"}) from exc
    except RuntimeError as exc:
        raise HTTPException(503, "Search unavailable. Check MiniLM and the local index.") from exc
