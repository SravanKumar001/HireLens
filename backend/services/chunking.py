import re
from uuid import uuid5, NAMESPACE_DNS


def _chunk_segment(text, document_type, filename, chunk_size, overlap, section, page, first_index):
    chunks = []
    start = 0
    index = first_index
    while start < len(text):
        end = min(start + chunk_size, len(text))
        if end < len(text):
            boundary = text.rfind(" ", start, end)
            if boundary > start:
                end = boundary
        chunk_text = text[start:end].strip()
        if chunk_text:
            stable_id = str(uuid5(
                NAMESPACE_DNS,
                f"{document_type}:{filename}:{index}:{chunk_text[:80]}",
            ))
            chunks.append({
                "id": stable_id,
                "text": chunk_text,
                "document_type": document_type,
                "filename": filename,
                "section": section,
                "page": page,
            })
            index += 1
        if end == len(text):
            break
        start = end - overlap if end - overlap > start else end
    return chunks


def chunk_document(text, document_type, filename, chunk_size=700, overlap=100, metadata=None):
    if chunk_size <= 0 or overlap < 0 or overlap >= chunk_size:
        raise ValueError("chunk_size must be positive and overlap must be smaller than chunk_size")
    if not text.strip():
        return []

    if metadata and metadata.get("format") == "pdf" and metadata.get("pages"):
        chunks = []
        index = 0
        for page_info in metadata["pages"]:
            start = page_info.get("start")
            end = page_info.get("end")
            page = page_info.get("page")
            valid_offsets = (
                isinstance(start, int)
                and not isinstance(start, bool)
                and isinstance(end, int)
                and not isinstance(end, bool)
                and 0 <= start <= end <= len(text)
            )
            if not valid_offsets or not isinstance(page, int) or isinstance(page, bool) or page < 1:
                chunks = []
                break
            page_text = re.sub(r"[^\S\n]+", " ", text[start:end]).strip()
            page_chunks = _chunk_segment(
                page_text,
                document_type,
                filename,
                chunk_size,
                overlap,
                f"Page {page}",
                page,
                index,
            )
            chunks.extend(page_chunks)
            index += len(page_chunks)
        if chunks:
            return chunks

    normalized_text = re.sub(r"[^\S\n]+", " ", text).strip()
    if not normalized_text:
        return []
    section = "Resume text" if document_type == "resume" else "Job description"
    if metadata and metadata.get("format") == "docx":
        section = "Document text"
    return _chunk_segment(
        normalized_text,
        document_type,
        filename,
        chunk_size,
        overlap,
        section,
        None,
        0,
    )
