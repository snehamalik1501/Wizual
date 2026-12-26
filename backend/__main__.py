import os
import secrets
from threading import Thread

from .main import DB_PATH
from .services.retriever import search_lock, get_model

import uvicorn

def warm_library():
    try:
        with search_lock:
            get_model()
    except Exception:
        print("Library warm-up unavailable. Check the local MiniLM cache.")


if __name__ == "__main__":
    if DB_PATH.is_file():
        Thread(target=warm_library,daemon=True).start()
    if not os.getenv("DIAGRAMAI_TOKEN"):
        os.environ["DIAGRAMAI_TOKEN"] = secrets.token_urlsafe(32)
        print("Private session token:", os.environ["DIAGRAMAI_TOKEN"], flush=True)
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000)
