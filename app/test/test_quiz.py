"""The document quiz: question count, passage choice and the checks on what the model writes."""
import json
import random

import pytest
from fastapi.testclient import TestClient
from langchain_chroma import Chroma

from app.main import app
from app.services.quiz_service import document_size, pick_passages, usable
from app.test.test_document_agent import WordEmbeddings


@pytest.fixture
def client(monkeypatch, tmp_path):
    store = Chroma("test", WordEmbeddings(), persist_directory=str(tmp_path / "chroma"))
    monkeypatch.setattr("app.main.load_vector_store", lambda: store)
    with TestClient(app) as test_client:
        yield test_client


def upload(client, name: str, text: str) -> str:
    response = client.post("/documents", files={"file": (name, text.encode(), "text/plain")})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def question(text: str, options: list[str], page: int = 1) -> dict:
    """As the model writes it, with the first option correct."""
    return {"question": text, "correct_answer": options[0], "wrong_answers": options[1:], "explanation": "Because.", "page": page}


def chunks(pages: list[int]) -> list[dict]:
    return [{"text": f"passage {i}", "metadata": {"page": page}} for i, page in enumerate(pages)]


def test_size_counts_pages_or_text_length():
    assert document_size(chunks([1, 1, 2, 3])) == 3
    assert document_size([{"text": "x" * 4500, "metadata": {"page": 1}}]) == 3


def test_passages_are_spread_over_the_whole_document():
    random.seed(1)
    picked = pick_passages(chunks(list(range(1, 21))), 4)
    assert [p["page"] for p in picked] == sorted(p["page"] for p in picked)
    assert [(p["page"] - 1) // 5 for p in picked] == [0, 1, 2, 3]
    assert len(pick_passages(chunks([1, 2]), 10)) == 2


def test_correct_option_follows_the_shuffle():
    random.seed(3)
    result = usable(question("Budget?", ["48200", "12000", "9000", "100"]), 1, {1})
    assert result["options"][result["answer"]] == "48200"
    assert sorted(result["options"]) == sorted(["48200", "12000", "9000", "100"])


@pytest.mark.parametrize("options", [
    ["a", "b", "c"],           # three options
    ["a", "b", "c", "d", "e"],  # five options
    ["a", "b", "c", "A."],     # a repeated option
    ["a", "b", "c", " "],      # an empty option
])
def test_broken_questions_are_dropped(options):
    assert usable(question("Q?", options), 1, {1}) is None


def test_unknown_page_falls_back_to_the_passage_page():
    assert usable(question("Q?", ["a", "b", "c", "d"], page=99), 2, {1, 2})["page"] == 2


def test_quiz_endpoint_suggests_a_count_and_returns_checked_questions(client):
    document_id = upload(client, "heron.txt", "Project Heron launch budget is 48200 euros. " * 60)
    llm = app.state.llm_client
    llm.json_replies = [json.dumps({"questions": [
        question("What is the Heron launch budget?", ["48200 euros", "12000 euros", "9000 euros", "100 euros"]),
        question("Broken?", ["a", "a", "b", "c"]),
    ]}), "not json"]

    size = client.get(f"/documents/{document_id}/quiz")
    response = client.post(f"/documents/{document_id}/quiz", json={"questions": 5})

    assert size.json() == {"suggested_questions": 5, "max_questions": 9}
    assert response.status_code == 200, response.text
    questions = response.json()["questions"]
    assert [q["question"] for q in questions] == ["What is the Heron launch budget?"]
    assert questions[0]["options"][questions[0]["answer"]] == "48200 euros"
    assert "heron.txt" in llm.prompts[0]


def test_quiz_errors(client):
    document_id = upload(client, "heron.txt", "Project Heron launch budget is 48200 euros.")
    assert client.get("/documents/missing/quiz").status_code == 404
    assert client.post(f"/documents/{document_id}/quiz", json={"questions": 50}).status_code == 422
    # One passage gives at most one question, however many are asked for.
    assert client.get(f"/documents/{document_id}/quiz").json() == {"suggested_questions": 1, "max_questions": 1}
    # The fake model writes no questions by default.
    response = client.post(f"/documents/{document_id}/quiz", json={"questions": 5})
    assert response.status_code == 502
    assert "no usable questions" in response.json()["detail"]
