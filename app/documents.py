"""Local document API storage and source adapters."""
from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Protocol
from uuid import uuid4
import sqlite3

from fastapi import HTTPException, UploadFile
from pypdf import PdfReader

from app.config import settings
from app.rag.ingestion import split_pages, prepare_documents


@dataclass(frozen=True)
class SourceDocument:
    document_id: str
    name: str
    source_type: str
    content: bytes
    media_type: str | None = None


class DocumentSource(Protocol):
    source_type: str

    async def receive(self, upload: UploadFile, storage_dir: Path) -> SourceDocument: ...


class LocalUploadSource:
    source_type = "upload"

    async def receive(self, upload: UploadFile, storage_dir: Path) -> SourceDocument:
        name = Path(upload.filename or "").name
        suffix = Path(name).suffix.lower()
        if not name or suffix not in {".pdf", ".txt"}:
            raise HTTPException(status_code=415, detail="Only PDF and TXT documents are supported")
        max_bytes = settings.max_upload_mb * 1024 * 1024
        content = await upload.read(max_bytes + 1)
        if len(content) > max_bytes:
            raise HTTPException(status_code=413, detail=f"Documents can be at most {settings.max_upload_mb} MB")
        if not content:
            raise HTTPException(status_code=400, detail="Uploaded document is empty")
        document_id = str(uuid4())
        storage_dir.mkdir(parents=True, exist_ok=True)
        (storage_dir / f"{document_id}{suffix}").write_bytes(content)
        return SourceDocument(document_id, name, self.source_type, content, upload.content_type)


def initialize_document_db(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS documents (
            id TEXT PRIMARY KEY, name TEXT NOT NULL, source_type TEXT NOT NULL,
            media_type TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS document_summaries (
            document_id TEXT PRIMARY KEY, summary TEXT NOT NULL
        )""")


def list_documents(db_path: Path) -> list[dict]:
    with sqlite3.connect(db_path) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute("SELECT id, name, source_type, media_type, created_at FROM documents ORDER BY created_at DESC, id").fetchall()
        return [dict(row) for row in rows]


def get_document(db_path: Path, document_id: str) -> dict | None:
    return next((row for row in list_documents(db_path) if row["id"] == document_id), None)


def rename_document(db_path: Path, vector_store, document: dict, name: str) -> dict:
    """Rename a document in its record and its chunks, keeping the file extension."""
    suffix = Path(document["name"]).suffix
    if not name.lower().endswith(suffix.lower()):
        name += suffix
    # Only metadata changes. Chroma.update_documents would embed every chunk again, so use the collection directly.
    chunk_ids = vector_store.get(where={"document_id": document["id"]}, include=[])["ids"]
    for start in range(0, len(chunk_ids), 1000):
        batch = chunk_ids[start:start + 1000]
        vector_store._collection.update(ids=batch, metadatas=[{"document_name": name}] * len(batch))
    with sqlite3.connect(db_path) as db:
        db.execute("UPDATE documents SET name = ? WHERE id = ?", (name, document["id"]))
    return {**document, "name": name}


def delete_document_record(db_path: Path, document_id: str) -> bool:
    with sqlite3.connect(db_path) as db:
        db.execute("DELETE FROM document_summaries WHERE document_id = ?", (document_id,))
        cursor = db.execute("DELETE FROM documents WHERE id = ?", (document_id,))
        return cursor.rowcount > 0


def get_summary(db_path: Path, document_id: str) -> str | None:
    with sqlite3.connect(db_path) as db:
        row = db.execute("SELECT summary FROM document_summaries WHERE document_id = ?", (document_id,)).fetchone()
        return row[0] if row else None


def save_summary(db_path: Path, document_id: str, summary: str) -> None:
    with sqlite3.connect(db_path) as db:
        db.execute("INSERT OR REPLACE INTO document_summaries (document_id, summary) VALUES (?, ?)", (document_id, summary))


def parse_source(source: SourceDocument) -> list[dict]:
    suffix = Path(source.name).suffix.lower()
    if suffix == ".pdf":
        try:
            reader = PdfReader(BytesIO(source.content))
        except Exception as exc:
            raise HTTPException(status_code=422, detail="Uploaded PDF could not be read") from exc
        pages = [{"page": number, "content": page.extract_text() or ""} for number, page in enumerate(reader.pages, 1)]
    elif suffix == ".txt":
        try:
            text = source.content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise HTTPException(status_code=422, detail="TXT files must use UTF-8 encoding") from exc
        pages = [{"page": 1, "content": text}]
    else:
        raise HTTPException(status_code=415, detail="Only PDF and TXT documents are supported")
    return pages


def ingest_source(source: SourceDocument, vector_store) -> int:
    chunks = split_pages(parse_source(source), source.name)
    if not chunks:
        raise HTTPException(status_code=422, detail="No extractable text found in document")
    for index, chunk in enumerate(chunks, 1):
        chunk.update(document_id=source.document_id, source_type=source.source_type, chunk_id=f"{source.document_id}_{index}", chunk_index=index)
    documents = prepare_documents(chunks)
    vector_store.add_documents(documents, ids=[doc.metadata["chunk_id"] for doc in documents])
    return len(documents)


def save_document_record(db_path: Path, source: SourceDocument) -> None:
    with sqlite3.connect(db_path) as db:
        db.execute("INSERT INTO documents (id, name, source_type, media_type) VALUES (?, ?, ?, ?)",
                   (source.document_id, source.name, source.source_type, source.media_type))


def document_chunks(vector_store, document_id: str) -> list[dict]:
    result = vector_store.get(where={"document_id": document_id}, include=["documents", "metadatas"])
    items = [{"text": text, "metadata": metadata} for text, metadata in zip(result.get("documents") or [], result.get("metadatas") or [])]
    return sorted(items, key=lambda item: (item["metadata"].get("page", 1), item["metadata"].get("chunk_index", 0)))
