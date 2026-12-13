from pathlib import Path
from unittest.mock import Mock

import pytest
from fastapi import HTTPException

from app.documents import (
    SourceDocument, document_chunks, get_document, ingest_source,
    initialize_document_db, list_documents, save_document_record,
)


def test_upload_source_ingests_text_with_document_metadata():
    store = Mock()
    source = SourceDocument("doc-1", "notes.txt", "upload", b"Functions are reusable blocks of code.")

    count = ingest_source(source, store)

    assert count == 1
    docs = store.add_documents.call_args.args[0]
    assert docs[0].page_content == "Functions are reusable blocks of code."
    assert docs[0].metadata["document_id"] == "doc-1"
    assert docs[0].metadata["source_type"] == "upload"
    assert store.add_documents.call_args.kwargs["ids"] == ["doc-1_1"]


def test_document_repository_lifecycle(tmp_path: Path):
    db_path = tmp_path / "documents.db"
    initialize_document_db(db_path)
    source = SourceDocument("doc-1", "notes.txt", "upload", b"Text", "text/plain")

    save_document_record(db_path, source)

    assert get_document(db_path, "doc-1")["name"] == "notes.txt"
    assert list_documents(db_path)[0]["source_type"] == "upload"


def test_document_chunks_are_sorted_by_page_and_chunk():
    store = Mock()
    store.get.return_value = {
        "documents": ["second", "first"],
        "metadatas": [{"page": 2, "chunk_index": 1}, {"page": 1, "chunk_index": 2}],
    }

    result = document_chunks(store, "doc-1")

    assert [item["text"] for item in result] == ["first", "second"]
    store.get.assert_called_once_with(where={"document_id": "doc-1"}, include=["documents", "metadatas"])


def test_invalid_document_encoding_fails_clearly():
    source = SourceDocument("doc-1", "notes.txt", "upload", b"\xff")
    with pytest.raises(HTTPException) as error:
        ingest_source(source, Mock())
    assert getattr(error.value, "status_code", None) == 422
