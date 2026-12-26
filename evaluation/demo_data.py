"""Export synthetic diagram and local retrieval results for the demo."""
import base64
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import pymupdf
from backend.services.pdf_processor import extract_pages
from backend.database import save_document
from backend.services.retriever import search_document

root = Path(__file__).parent
source = root/"books"/"Library.pdf"
with pymupdf.open(source) as pdf:
    pic = pdf[1].get_pixmap(matrix=pymupdf.Matrix(2,2),clip=pymupdf.Rect(35,568,560,660))
    image = "data:image/png;base64," + base64.b64encode(pic.tobytes()).decode()
with TemporaryDirectory() as temp:
    db = Path(temp)/"demo.sqlite"
    doc = save_document(db,source.name,extract_pages(source.read_bytes()))
    questions = ["Which colour card identifies book returns?", "How many minutes does book returns take?"]
    data = dict(image=image,doc=doc,questions=questions,rows=[search_document(db,doc,q) for q in questions])
    Path(sys.argv[1]).write_text(json.dumps(data),encoding="utf8")
