"""Keep the suite offline: no Ollama, embedding model, MCP subprocess or real databases."""
from unittest.mock import Mock

import pytest
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from app.config import settings


class FakeChatModel(BaseChatModel):
    """Answers every message with fixed text and counts one token per word."""

    @property
    def _llm_type(self) -> str:
        return "fake"

    def bind_tools(self, tools, **kwargs):
        return self

    def get_num_tokens_from_messages(self, messages, tools=None) -> int:
        return sum(len(str(message.content).split()) for message in messages)

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content="fake answer"))])


class FakeLLMClient:
    """Stands in for OllamaClient; each summary is numbered so updates are visible."""

    def __init__(self, *args, **kwargs):
        self.client = FakeChatModel()
        self.prompts = []

    def invoke(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return f"summary {len(self.prompts)}"


@pytest.fixture(autouse=True)
def offline_app(monkeypatch, tmp_path):
    async def no_mcp_tools(self, **kwargs):
        return []

    monkeypatch.setattr("app.main.MultiServerMCPClient.get_tools", no_mcp_tools)
    monkeypatch.setattr("app.main.OllamaClient", FakeLLMClient)
    monkeypatch.setattr("app.main.load_vector_store", Mock)
    monkeypatch.setattr(settings, "document_db_path", tmp_path / "documents.db")
    monkeypatch.setattr(settings, "uploads_directory", tmp_path / "uploads")
    monkeypatch.setattr(settings, "checkpoint_db_path", tmp_path / "checkpoint.db")
