from threading import Lock

import pymupdf

# PyMuPDF cannot process documents concurrently in multiple threads.
_parser = Lock()


def extract_pages(data: bytes) -> list[str]:
    if not data.startswith(b"%PDF-"):
        raise ValueError("Missing PDF header.")
    try:
        with _parser, pymupdf.open(stream=data, filetype="pdf") as pdf:
            if pdf.needs_pass:
                raise ValueError("Unlock the PDF before uploading.")
            if pdf.is_repaired or not pdf.is_pdf:
                raise ValueError("Damaged PDF. Export a fresh copy.")
            if len(pdf) > 1500:
                raise ValueError("Split the PDF into sections of at most 1500 pages.")
            pages = [page.get_text("text", sort=True).strip() for page in pdf]
    except (pymupdf.FileDataError, RuntimeError, pymupdf.mupdf.FzErrorBase) as exc:
        raise ValueError("Unreadable PDF. Export a fresh copy.") from exc
    if not any(pages):
        raise ValueError("No extractable text. Scanned PDFs need OCR before upload.")
    return pages
