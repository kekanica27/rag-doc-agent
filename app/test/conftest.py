"""Keep the suite offline: no Ollama, embedding model or real databases."""
from unittest.mock import Mock

import pytest
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from app.config import settings


class FakeChatModel(BaseChatModel):
    """Plays back scripted messages, then fixed text. Counts one token per word."""

    script: list[AIMessage | Exception] = []
    model_config = {"arbitrary_types_allowed": True}

    @property
    def _llm_type(self) -> str:
        return "fake"

    def bind_tools(self, tools, **kwargs):
        return self

    def get_num_tokens_from_messages(self, messages, tools=None) -> int:
        return sum(len(str(message.content).split()) for message in messages)

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        message = self.script.pop(0) if self.script else AIMessage(content="fake answer")
        if isinstance(message, Exception):
            raise message
        return ChatResult(generations=[ChatGeneration(message=message)])


class FakeLLMClient:
    """Stands in for OllamaClient; each summary is numbered so updates are visible."""

    def __init__(self, *args, **kwargs):
        self.client = FakeChatModel()
        self.prompts = []
        self.json_replies: list[str] = []  # played back by invoke_json, one per call

    def invoke(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return f"summary {len(self.prompts)}"

    def invoke_json(self, prompt: str, schema: dict) -> str:
        self.prompts.append(prompt)
        return self.json_replies.pop(0) if self.json_replies else '{"questions": []}'


@pytest.fixture(autouse=True)
def offline_app(monkeypatch, tmp_path):
    monkeypatch.setattr("app.main.OllamaClient", FakeLLMClient)
    monkeypatch.setattr("app.main.load_vector_store", Mock)
    monkeypatch.setattr(settings, "document_db_path", tmp_path / "documents.db")
    monkeypatch.setattr(settings, "uploads_directory", tmp_path / "uploads")
    monkeypatch.setattr(settings, "checkpoint_db_path", tmp_path / "checkpoint.db")
