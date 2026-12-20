from unittest.mock import Mock

from langchain_core.documents import Document

from app.rag.retrieval import retrieve_context


def chunk(text, name, page):
    return Document(page_content=text, metadata={"document_name": name, "page": page, "chunk_id": f"{name}-{page}"})


def test_retrieve_context_drops_distant_chunks_and_deduplicates_sources():
    store = Mock()
    store.similarity_search_with_score.return_value = [
        (chunk("near", "b.pdf", 2), 0.2),
        (chunk("same page", "b.pdf", 2), 0.3),
        (chunk("other document", "a.pdf", 1), 0.4),
        (chunk("too far", "c.pdf", 9), 1.5),
    ]

    result = retrieve_context("question", store, top_k=4, threshold=1, filters={"document_id": "x"})

    assert result["context"] == (
        "[b.pdf, page 2]\nnear\n\n---\n\n[b.pdf, page 2]\nsame page\n\n---\n\n[a.pdf, page 1]\nother document"
    )
    assert result["sources"] == [
        {"document_name": "a.pdf", "page": 1, "document_id": None},
        {"document_name": "b.pdf", "page": 2, "document_id": None},
    ]
    assert [item["distance"] for item in result["chunks"]] == [0.2, 0.3, 0.4]
    store.similarity_search_with_score.assert_called_once_with(query="question", k=4, filter={"document_id": "x"})
