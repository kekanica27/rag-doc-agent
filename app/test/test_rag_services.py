import sqlite3
from unittest.mock import Mock

import pytest

from app.services import rag_service
from fastapi.testclient import TestClient
from app.main import app
from langchain_core.documents import Document


def test_search_retrieval_error(monkeypatch):

    def mock_generate_response(*args, **kwargs):
        from app.services.rag_service import RetrievalError
        raise RetrievalError("Failed to retrieve document context")

    monkeypatch.setattr(
        "app.main.load_vector_store",
        lambda: None
    )

    monkeypatch.setattr("app.main.list_documents", lambda _path: [{"id": "doc-a"}])
    monkeypatch.setattr(
        "app.main.generate_response",
        mock_generate_response
    )

    with TestClient(app) as client:
        response = client.post(
            "/documents/search",
            json={"question": "How is a function defined in Python?"}
        )

    assert response.status_code == 503
    assert "unavailable" in response.json()["detail"].lower()

def test_search_generation_error(monkeypatch):

    def mock_generate_response(*args, **kwargs):
        from app.services.rag_service import GenerationError
        raise GenerationError("Failed to generate answer")

    monkeypatch.setattr(
        "app.main.load_vector_store",
        lambda: None
    )

    monkeypatch.setattr("app.main.list_documents", lambda _path: [{"id": "doc-a"}])
    monkeypatch.setattr(
        "app.main.generate_response",
        mock_generate_response
    )

    with TestClient(app) as client:
        response = client.post("/documents/search", json={"question": "How is a function defined in Python?"})

    assert response.status_code == 502
    assert "failed to generate answer" in response.json()["detail"].lower()



def test_search_no_context(monkeypatch):

    def mock_generate_response(*args, **kwargs):
        return{
            "answer": "I don't have enough information to answer.",
            "sources": []
        }

    monkeypatch.setattr(
        "app.main.load_vector_store",
        lambda: None
    )

    monkeypatch.setattr("app.main.list_documents", lambda _path: [{"id": "doc-a"}])
    monkeypatch.setattr(
        "app.main.generate_response",
        mock_generate_response
    )

    with TestClient(app) as client:
        response = client.post("/documents/search", json={"question": "How is a function defined in Python?"})

    assert response.status_code == 200
    assert response.json()["answer"] == "I don't have enough information to answer."
    assert response.json()["sources"] == []

@pytest.mark.parametrize(
    "req",
    [
        {"question": ""},
        {"question": "     "},
        {"question": "How is a function defined in python?", "top_k": 0},
        {"question": "How is a function defined in python?", "top_k": 11},
    ]
)
def test_request_validation_error(req, monkeypatch):

    monkeypatch.setattr(
        "app.main.load_vector_store",
        lambda: None
    )
    with TestClient(app) as client:
        response = client.post("/documents/search", json=req)
    assert response.status_code == 422
    assert "detail" in response.json()

def test_llm_errors(monkeypatch):

    class MockLLM:
        def invoke(self, prompt):
            raise RuntimeError("Ollama failed")

    mock_llm = MockLLM()

    def mock_retrieve_context(*args, **kwargs):
        return {
            "chunks": "Custom chunks",
            "context": "Custom retrieval",
            "sources": ["custom source"]
        }

    monkeypatch.setattr('app.services.rag_service.retrieve_context', mock_retrieve_context)

    with pytest.raises(rag_service.GenerationError) as exc_info:
        rag_service.generate_response(
            "How is function defined in Python?",
            vector_store=None,
            llm_client= mock_llm
        )

    assert isinstance(exc_info.value.__cause__, RuntimeError)


def test_agent_invoke_error(monkeypatch):

    async def mock_agent_invoke(*args, **kwargs):
        raise RuntimeError("Agent failed")

    with TestClient(app) as client:
        monkeypatch.setattr(app.state.agent, "ainvoke", mock_agent_invoke)
        response = client.post("/agent/ask", json={"question": "How is a function defined in Python?", "thread_id":"test_1"})

    assert response.status_code == 502
    assert response.json()["detail"] == "Agent execution failed"

def test_agent_request_missing_question_error():

    with TestClient(app) as client:
        response = client.post("/agent/ask", json={"thread_id":"test_1"})

    assert response.status_code == 422

def test_agent_request_missing_thread():
    with TestClient(app) as client:
        response = client.post("/agent/ask", json={"question":"How is function defined in Python?"})

    assert response.status_code == 422

def test_agent_not_invoked(monkeypatch):

    agent = Mock()

    with TestClient(app) as client:
        monkeypatch.setattr(app.state,"agent", agent)
        response = client.post("/agent/ask", json={"question": "", "thread_id":"test_1"})

        assert response.status_code == 422
        agent.ainvoke.assert_not_called()

def test_agent_not_invoked_empty_thread(monkeypatch):

    agent = Mock()

    with TestClient(app) as client:
        monkeypatch.setattr(app.state,"agent", agent)
        response = client.post("/agent/ask", json={"question": "How is function defined in Python", "thread_id":""})

        assert response.status_code == 422
        agent.ainvoke.assert_not_called()


def test_search_documents_across_selected_ids_and_excludes_unselected(monkeypatch):
    class FilteredVectorStore:
        documents = [
            Document(page_content="Alpha material", metadata={"document_id": "doc-a", "document_name": "alpha.pdf", "page": 2, "chunk_id": "a1"}),
            Document(page_content="Beta material", metadata={"document_id": "doc-b", "document_name": "beta.pdf", "page": 4, "chunk_id": "b1"}),
            Document(page_content="Gamma material", metadata={"document_id": "doc-c", "document_name": "gamma.pdf", "page": 1, "chunk_id": "c1"}),
        ]

        def similarity_search_with_score(self, query, k, filter=None):
            selected = set(filter["document_id"]["$in"])
            return [(document, 0.1) for document in self.documents if document.metadata["document_id"] in selected][:k]

    store = FilteredVectorStore()
    monkeypatch.setattr("app.main.load_vector_store", lambda: store)
    monkeypatch.setattr("app.main.list_documents", lambda _path: [
        {"id": "doc-a"}, {"id": "doc-b"}, {"id": "doc-c"},
    ])
    monkeypatch.setattr("app.services.rag_service.generate_answer", lambda question, context, llm_client: context)

    with TestClient(app) as client:
        across = client.post("/documents/search", json={"question": "material", "document_ids": ["doc-a", "doc-b"]})
        narrowed = client.post("/documents/search", json={"question": "material", "document_ids": ["doc-a"]})

    assert across.status_code == 200
    assert {source["document_name"] for source in across.json()["sources"]} == {"alpha.pdf", "beta.pdf"}
    assert {source["page"] for source in across.json()["sources"]} == {2, 4}
    assert "Alpha material" in across.json()["answer"]
    assert "Beta material" in across.json()["answer"]
    assert narrowed.status_code == 200
    assert narrowed.json()["sources"] == [{"document_name": "alpha.pdf", "page": 2, "document_id": "doc-a"}]
    assert "Gamma material" not in narrowed.json()["answer"]


@pytest.mark.parametrize("document_ids", [[], [" "]])
def test_search_documents_rejects_empty_ids(document_ids):
    with TestClient(app) as client:
        response = client.post("/documents/search", json={"question": "material", "document_ids": document_ids})
    assert response.status_code == 422


def test_search_documents_rejects_unknown_id(monkeypatch):
    monkeypatch.setattr("app.main.list_documents", lambda _path: [{"id": "doc-a"}])
    with TestClient(app) as client:
        response = client.post("/documents/search", json={"question": "material", "document_ids": ["missing"]})
    assert response.status_code == 404
