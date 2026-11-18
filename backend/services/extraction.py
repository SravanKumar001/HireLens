from pathlib import Path
import pymupdf
from docx import Document


def normalize(text):
    lines = [" ".join(line.split()) for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def extract_document(path, suffix):
    suffix = suffix.lower()
    if suffix == ".pdf":
        text_parts = []
        metadata = []
        offsets = []
        cursor = 0
        with pymupdf.open(path) as pdf:
            for number, page in enumerate(pdf, start=1):
                page_text = normalize(page.get_text("text"))
                if page_text:
                    separator = 2 if text_parts else 0
                    start = cursor
                    text_parts.append(page_text)
                    cursor += len(page_text) + separator
                    offsets.append({"page": number, "characters": len(page_text), "start": start, "end": cursor})
                    metadata.append(offsets[-1])
        return {"text": "\n\n".join(text_parts), "metadata": {"pages": metadata, "format": "pdf"}}
    if suffix == ".docx":
        document = Document(path)
        paragraphs = []
        for index, paragraph in enumerate(document.paragraphs, start=1):
            text = normalize(paragraph.text)
            if text:
                paragraphs.append(text)
        return {
            "text": "\n".join(paragraphs),
            "metadata": {"paragraphs": len(paragraphs), "format": "docx"},
        }
    if suffix == ".txt":
        text = Path(path).read_text(encoding="utf-8", errors="replace")
        return {"text": normalize(text), "metadata": {"format": "txt"}}
    raise ValueError("Unsupported file type")
