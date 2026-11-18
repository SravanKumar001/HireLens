import re
from uuid import uuid5, NAMESPACE_DNS


def chunk_document(text, document_type, filename, chunk_size=700, overlap=100, metadata=None):
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    if len(text) <= chunk_size:
        stable_id = str(uuid5(NAMESPACE_DNS, f"{document_type}:{filename}:0:{text[:80]}"))
        section = f"{document_type.title()} section 1"
        page = None
        if metadata and metadata.get("format") == "pdf":
            section = "Page 1" if metadata.get("pages") else section
            page = metadata["pages"][0]["page"] if metadata.get("pages") else None
        elif metadata and metadata.get("format") == "docx":
            section = "Paragraph 1"
        return [{
            "id": stable_id,
            "text": text,
            "document_type": document_type,
            "filename": filename,
            "section": section,
            "page": page,
        }]
    chunks = []
    start = 0
    index = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        if end < len(text):
            boundary = text.rfind(" ", start, end)
            if boundary > start:
                end = boundary
        chunk_text = text[start:end].strip()
        stable_id = str(uuid5(NAMESPACE_DNS, f"{document_type}:{filename}:{index}:{chunk_text[:80]}"))
        page = None
        section = f"{document_type.title()} section {index + 1}"
        if metadata and document_type == "resume":
            if metadata.get("format") == "pdf":
                middle = (start + end) // 2
                for page_entry in metadata.get("pages", []):
                    if page_entry["start"] <= middle <= page_entry["end"]:
                        page = page_entry["page"]
                        section = f"Page {page}"
                        break
            elif metadata.get("format") == "docx":
                section = f"Paragraph {min(index + 1, metadata.get('paragraphs', index + 1))}"
        chunks.append({
            "id": stable_id,
            "text": chunk_text,
            "document_type": document_type,
            "filename": filename,
            "section": section,
            "page": page,
        })
        start = end - overlap if end - overlap > start else end
        index += 1
    return chunks
