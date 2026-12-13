"""Upload, search, summarize and compare through the real API, agent graph and a temporary Chroma store."""
import json
import re
import zlib

import pytest
from fastapi.testclient import TestClient
from langchain_chroma import Chroma
from langchain_core.embeddings import Embeddings
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from app.agents.agent import HISTORY_TOKEN_LIMIT, recent_history
from app.config import settings
from app.main import app
from app.mcp_server import server as mcp_server
from app.services.document_service import generate_summary, group_texts
from app.test.conftest import FakeChatModel

HERON = "Project Heron launch budget is 48200 euros."
EGRET = "Project Egret launch budget is 9100 euros."


class WordEmbeddings(Embeddings):
    """Texts that share words are close together."""

    def embed_query(self, text):
        vector = [0.0] * 256
        for word in re.findall(r"\w+", text.lower()):
            vector[zlib.crc32(word.encode()) % 256] += 1
        length = sum(value * value for value in vector) ** 0.5 or 1
        return [value / length for value in vector]

    def embed_documents(self, texts):
        return [self.embed_query(text) for text in texts]


@pytest.fixture
def client(monkeypatch, tmp_path):
    store = Chroma("test", WordEmbeddings(), persist_directory=str(tmp_path / "chroma"))
    monkeypatch.setattr("app.main.load_vector_store", lambda: store)
    monkeypatch.setattr(mcp_server, "get_vector_store", lambda: store)
    with TestClient(app) as test_client:
        yield test_client


def upload(client, name, text):
    response = client.post("/documents", files={"file": (name, text.encode(), "text/plain")})
    assert response.status_code == 201
    return response.json()["id"]


def ask_agent(client, *calls):
    """Have the model make the given tool calls, then answer. Returns the response and tool outputs."""
    messages = [
        AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": f"call-{index}"}])
        for index, (name, args) in enumerate(calls)
    ]
    app.state.llm_client.client.script = [*messages, AIMessage(content="done")]
    response = client.post("/agent/ask", json={"question": "question", "thread_id": "t"})
    assert response.status_code == 200
    state = client.portal.call(app.state.agent.aget_state, {"configurable": {"thread_id": "t"}})
    outputs = [m.content for m in state.values["messages"] if m.type == "tool"]
    return response.json(), outputs[-len(calls):]


def test_agent_searches_uploaded_document_and_reports_sources(client):
    upload(client, "heron.txt", HERON)
    arguments = {"query": "Heron launch budget"}

    body, outputs = ask_agent(client, ("search_documents", arguments))

    assert HERON in outputs[0]
    assert body == {
        "answer": "done",
        "thread_id": "t",
        "sources": [{"document_name": "heron.txt", "page": 1}],
        "steps": [{"tool": "search_documents", "arguments": arguments}],
    }


def test_sources_and_steps_cover_only_the_latest_question(client):
    upload(client, "heron.txt", HERON)
    ask_agent(client, ("search_documents", {"query": "Heron launch budget"}))

    body, _ = ask_agent(client, ("list_documents", {}))

    assert body["sources"] == []
    assert [step["tool"] for step in body["steps"]] == ["list_documents"]


def test_search_can_be_limited_to_named_documents(client):
    upload(client, "heron.txt", HERON)
    upload(client, "egret.txt", EGRET)

    body, outputs = ask_agent(client, ("search_documents", {"query": "launch budget", "document_names": ["Egret"]}))

    assert EGRET in outputs[0] and HERON not in outputs[0]
    assert body["sources"] == [{"document_name": "egret.txt", "page": 1}]


def test_compare_returns_passages_from_each_document(client):
    upload(client, "heron.txt", HERON)
    upload(client, "egret.txt", EGRET)

    body, outputs = ask_agent(
        client, ("compare_documents", {"document_names": ["heron.txt", "egret.txt"], "topic": "launch budget"})
    )

    assert HERON in outputs[0] and EGRET in outputs[0]
    assert len(body["sources"]) == 2


def test_unknown_and_ambiguous_names_are_explained_to_the_model(client):
    upload(client, "report 2025.txt", HERON)
    upload(client, "report 2026.txt", EGRET)

    _, outputs = ask_agent(
        client,
        ("summarize_document", {"document_name": "invoice"}),
        ("summarize_document", {"document_name": "report"}),
        ("compare_documents", {"document_names": ["2025", "report 2025.txt"], "topic": "budget"}),
    )

    assert "No document matches 'invoice'" in outputs[0] and "report 2025.txt" in outputs[0]
    assert "matches several documents" in outputs[1]
    assert "at least two different documents" in outputs[2]


def test_summary_is_generated_once_and_removed_with_the_document(client):
    document_id = upload(client, "heron.txt", HERON)

    first = client.post(f"/documents/{document_id}/summary")
    body, outputs = ask_agent(client, ("summarize_document", {"document_name": "heron.txt"}))

    assert first.json()["summary"] == "summary 1"
    assert "summary 1" in outputs[0]
    assert len(app.state.llm_client.prompts) == 1
    assert body["sources"] == [{"document_name": "heron.txt", "page": None}]

    assert client.delete(f"/documents/{document_id}").status_code == 204
    assert client.post(f"/documents/{document_id}/summary").status_code == 404
    _, outputs = ask_agent(client, ("search_documents", {"query": "Heron launch budget"}), ("list_documents", {}))
    assert outputs == ["No relevant passages were found.", "No documents have been uploaded yet."]


def test_renamed_document_is_found_and_cited_by_its_new_name(client):
    document_id = upload(client, "heron.txt", HERON)

    response = client.patch(f"/documents/{document_id}", json={"name": " Launch plan "})

    assert response.status_code == 200
    assert response.json()["name"] == "Launch plan.txt"
    assert client.get(f"/documents/{document_id}").json()["name"] == "Launch plan.txt"
    body, outputs = ask_agent(
        client, ("search_documents", {"query": "Heron launch budget", "document_names": ["Launch plan.txt"]})
    )
    assert HERON in outputs[0]
    assert body["sources"] == [{"document_name": "Launch plan.txt", "page": 1}]


def test_invalid_renames_are_rejected(client):
    document_id = upload(client, "heron.txt", HERON)

    for name in ("", "   ", "two\nlines", "x" * 201):
        assert client.patch(f"/documents/{document_id}", json={"name": name}).status_code == 422
    assert client.patch("/documents/unknown", json={"name": "new"}).status_code == 404
    assert client.get(f"/documents/{document_id}").json()["name"] == "heron.txt"


def stream(client, *script, thread_id="s"):
    app.state.llm_client.client.script = list(script)
    response = client.post("/agent/stream", json={"question": "Summarize it", "thread_id": thread_id})
    assert response.status_code == 200
    return [json.loads(line) for line in response.text.splitlines()]


def test_stream_reports_steps_then_answer_without_leaking_tool_output(client):
    upload(client, "heron.txt", HERON)
    arguments = {"document_name": "heron.txt"}
    call = AIMessage(content="", tool_calls=[{"name": "summarize_document", "args": arguments, "id": "1"}])

    events = stream(client, call, AIMessage(content="It is about Heron."))

    step = {"tool": "summarize_document", "arguments": arguments}
    turn = {
        "question": "Summarize it",
        "answer": "It is about Heron.",
        "sources": [{"document_name": "heron.txt", "page": None}],
        "steps": [step],
    }
    assert events == [
        {"type": "step", **step},
        {"type": "token", "text": "It is about Heron."},
        {"type": "done", **turn},
    ]
    assert client.get("/agent/threads/s").json() == [turn]


def test_interrupted_run_reports_an_error_and_leaves_the_thread_usable(client):
    events = stream(client, RuntimeError("model is down"))
    assert [item["type"] for item in events] == ["error"]
    assert "model is down" not in events[0]["detail"]

    assert stream(client, AIMessage(content="back"))[-1]["answer"] == "back"
    assert [turn["answer"] for turn in client.get("/agent/threads/s").json()] == [None, "back"]


def test_unknown_thread_is_empty(client):
    assert client.get("/agent/threads/nothing-here").json() == []


def test_upload_over_the_limit_is_rejected(client, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_mb", 0)
    response = client.post("/documents", files={"file": ("big.txt", b"x", "text/plain")})
    assert response.status_code == 413
    assert client.get("/documents").json() == []


class RecordingLLM:
    def __init__(self, reply):
        self.reply, self.prompts = reply, []

    def invoke(self, prompt):
        self.prompts.append(prompt)
        return self.reply


def test_long_document_is_summarized_in_sections():
    llm = RecordingLLM("short")
    texts = [f"part-{number} " + "x" * 400 for number in range(10)]

    assert generate_summary("long.pdf", texts, llm, max_chars=1000) == "short"

    assert len(llm.prompts) == 6  # five sections of two parts, then the final summary
    assert all(any(f"part-{number} " in prompt for prompt in llm.prompts) for number in range(10))
    assert all(len(prompt) < 1500 for prompt in llm.prompts)


def test_summary_ends_when_the_model_does_not_condense():
    llm = RecordingLLM("y" * 5000)
    generate_summary("long.pdf", ["x" * 900] * 4, llm, max_chars=1000)
    assert len(llm.prompts) == 5
    assert len(llm.prompts[-1]) < 1500


def test_group_texts_keeps_order_and_limit():
    assert group_texts(["aa", "bb", "cc"], max_chars=6) == ["aa\n\nbb", "cc"]


def test_question_survives_when_tool_results_exceed_the_history_limit():
    messages = [
        HumanMessage("old question"),
        AIMessage("old answer"),
        HumanMessage("current question"),
        AIMessage("", tool_calls=[{"name": "search_documents", "args": {}, "id": "1"}]),
        ToolMessage("word " * (HISTORY_TOKEN_LIMIT + 1), tool_call_id="1"),
    ]
    assert recent_history(messages, FakeChatModel()) == messages[2:]


@pytest.mark.asyncio
async def test_mcp_server_exposes_document_tools():
    assert {tool.name for tool in await mcp_server.mcp.list_tools()} == {"list_documents", "search_documents"}


def test_mcp_search_uses_uploaded_documents(client):
    upload(client, "heron.txt", HERON)
    assert mcp_server.list_documents()[0]["name"] == "heron.txt"
    assert HERON in mcp_server.search_documents("Heron launch budget")["context"]
    assert "No document matches" in mcp_server.search_documents("budget", ["invoice"])["context"]
