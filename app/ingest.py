import io

import docx
import pymupdf
from docx.table import Table
from google.genai import types

from app.llm import generate

#Card size limits for chunking, overlapping between chunks and estimated chars per page dfor docx
CHUNK_SIZE = 1000
OVERLAP = 150
CHARS_PER_PAGE = 3000

#Merges spaces into a single space and line breaks and tabs
def clean(text):
    return " ".join(text.split())

#Turns a table into list of strings, merges continuation rows
def table_rows(rows):
    merged = []
    for row in [[clean(cell or "") for cell in row] for row in rows]:
        if merged and (not row[0] or not any(row[1:])): #if first cell is empty or all other cells are empty, merge with previous row
            merged[-1] = [clean(f"{old} {new}") for old, new in zip(merged[-1], row)]
        else:
            merged.append(row)
    header, *body = merged
    return [" | ".join(f"{name}: {cell}" for name, cell in zip(header, row)) for row in body]

#For pages that are images, uses OCR to extract text from image
def ocr(page):
    image = page.get_pixmap(dpi=200).tobytes("png")
    response = generate([
        types.Part.from_bytes(data=image, mime_type="image/png"),
        "Transcribe all text on this page exactly as written. Put a blank line between paragraphs. Return only the text.",
    ])
    return [clean(part) for part in response.text.split("\n\n") if part.strip()]

#Reads a pdf and return a list of pages, if found tables they get extracted by function table_rows
def pdf_pages(data):
    pages = []
    for number, page in enumerate(pymupdf.open(stream=data, filetype="pdf"), 1):
        tables = page.find_tables().tables
        units, done = [], set()
        for x0, y0, x1, y1, text, _, kind in page.get_text("blocks"):
            if kind != 0:
                continue
            center = pymupdf.Point((x0 + x1) / 2, (y0 + y1) / 2)
            table = next((i for i, t in enumerate(tables) if center in pymupdf.Rect(t.bbox)), None)
            if table is None:
                units.append(clean(text))
            elif table not in done:
                done.add(table)
                units.extend(table_rows(tables[table].extract()))
        units = [unit for unit in units if unit]
        if not units and page.get_images():
            units = ocr(page)
        pages.append((number, False, units))
    return pages

#Reads docx and return pages, for tables use table_rows, if no page breaks are found it estimates pages on char count
def docx_pages(data):
    units, breaks = [], 0
    for item in docx.Document(io.BytesIO(data)).iter_inner_content():
        if isinstance(item, Table):
            texts = table_rows([[cell.text for cell in row.cells] for row in item.rows])
        else:
            breaks += len(item.rendered_page_breaks)
            texts = [clean(item.text)]
        units += [(breaks, text) for text in texts if text]

    pages, chars = {}, 0
    for page_breaks, text in units:
        page = page_breaks + 1 if breaks else chars // CHARS_PER_PAGE + 1
        pages.setdefault(page, []).append(text)
        chars += len(text)
    return [(page, not breaks, texts) for page, texts in pages.items()]

#Paragpahs are split into chunks with overlap
def split(units):
    chunks, current = [], []
    for unit in units:
        if current and len("\n".join(current + [unit])) > CHUNK_SIZE:
            chunks.append("\n".join(current))
            overlap = []
            for previous in reversed(current):
                if len("\n".join([previous] + overlap)) > OVERLAP:
                    break
                overlap.insert(0, previous)
            current = overlap
        current.append(unit)
    if current:
        chunks.append("\n".join(current))
    return chunks

#Picks pdf or docx based on extension, splits first into pages then into chunks
def chunk_document(name, data):
    pages = pdf_pages(data) if name.lower().endswith(".pdf") else docx_pages(data)
    return [
        {"doc": name, "page": page, "estimated": estimated, "text": text}
        for page, estimated, units in pages
        for text in split(units)
    ]
