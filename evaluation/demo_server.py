"""Disposable loopback library used only by the Chrome test."""
import base64
import json
import os
import sys
from pathlib import Path
import pymupdf
import uvicorn
from backend import main
from backend.services.retriever import search_document

if __name__ == "__main__":
    folder = Path(sys.argv[1])
    main.DB_PATH = folder / "library.sqlite"
    source = Path(__file__).parent / "books" / "Library.pdf"
    if not main.DB_PATH.exists():
        doc = main.save_document(main.DB_PATH, source.name, main.extract_pages(source.read_bytes()))
        search_document(main.DB_PATH, doc, "book returns")
        with pymupdf.open(source) as pdf:
            pic = pdf[1].get_pixmap(matrix=pymupdf.Matrix(2,2), clip=pymupdf.Rect(35,568,560,660))
            image = "data:image/png;base64," + base64.b64encode(pic.tobytes()).decode()
        (folder/"demo.json").write_text(json.dumps(dict(image=image,doc=doc)))
    elif len(sys.argv) > 3:
        search_document(main.DB_PATH, json.loads((folder/"demo.json").read_text())["doc"], "book returns")
    uvicorn.run(main.app, host="127.0.0.1", port=int(sys.argv[2]), log_level="warning")
