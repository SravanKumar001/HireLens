from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile

import pymupdf
from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from docx.table import Table
from docx.text.paragraph import Paragraph
from lxml.etree import XMLSyntaxError


class DocumentExtractionError(Exception):
    pass


def normalize(text):
    lines = [" ".join(line.split()) for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def _table_text(table):
    rows = []
    for row in table.rows:
        cells = []
        seen_cells = set()
        for cell in row.cells:
            cell_id = id(cell._tc)
            if cell_id in seen_cells:
                continue
            seen_cells.add(cell_id)
            parts = [normalize(paragraph.text) for paragraph in cell.paragraphs]
            parts.extend(_table_text(nested) for nested in cell.tables)
            cell_text = " ".join(part for part in parts if part)
            if cell_text:
                cells.append(cell_text)
        if cells:
            rows.append(" | ".join(cells))
    return "\n".join(rows)


def extract_document(path, suffix):
    suffix = suffix.lower()
    if suffix == ".pdf":
        text_parts = []
        metadata = []
        cursor = 0
        source = (
            {"stream": bytes(path), "filetype": suffix.lstrip(".")}
            if isinstance(path, (bytes, bytearray, memoryview))
            else {"filename": path}
        )
        try:
            with pymupdf.open(**source) as pdf:
                for number, page in enumerate(pdf, start=1):
                    page_text = normalize(page.get_text("text"))
                    if page_text:
                        separator = 2 if text_parts else 0
                        cursor += separator
                        start = cursor
                        text_parts.append(page_text)
                        cursor += len(page_text)
                        metadata.append({
                            "page": number,
                            "characters": len(page_text),
                            "start": start,
                            "end": cursor,
                        })
        except RuntimeError as exc:
            raise DocumentExtractionError(
                "The PDF could not be read. It may be damaged or password-protected."
            ) from exc
        return {"text": "\n\n".join(text_parts), "metadata": {"pages": metadata, "format": "pdf"}}
    if suffix == ".docx":
        try:
            source = BytesIO(path) if isinstance(path, (bytes, bytearray, memoryview)) else path
            document = Document(source)
            headers = []
            footers = []
            for section in document.sections:
                for paragraph in section.header.paragraphs:
                    text = normalize(paragraph.text)
                    if text and text not in headers:
                        headers.append(text)
                for paragraph in section.footer.paragraphs:
                    text = normalize(paragraph.text)
                    if text and text not in footers:
                        footers.append(text)
            paragraphs = headers
            for block in document.iter_inner_content():
                if isinstance(block, Paragraph):
                    text = normalize(block.text)
                elif isinstance(block, Table):
                    text = _table_text(block)
                else:
                    continue
                if text:
                    paragraphs.append(text)
            paragraphs.extend(footers)
        except (PackageNotFoundError, BadZipFile, XMLSyntaxError, EOFError) as exc:
            raise DocumentExtractionError(
                "The DOCX could not be read. Verify that it is a valid, uncorrupted document."
            ) from exc
        return {
            "text": "\n".join(paragraphs),
            "metadata": {"paragraphs": len(paragraphs), "format": "docx"},
        }
    if suffix == ".txt":
        if isinstance(path, (bytes, bytearray, memoryview)):
            text = bytes(path).decode("utf-8", errors="replace")
        else:
            text = Path(path).read_text(encoding="utf-8", errors="replace")
        return {"text": normalize(text), "metadata": {"format": "txt"}}
    raise ValueError("Unsupported file type")
