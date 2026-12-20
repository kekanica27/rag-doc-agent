from typing import Protocol, Any


class LLMClient(Protocol):
    def invoke(self, prompt: str) -> Any:
        pass

    def invoke_json(self, prompt: str, schema: dict) -> str:
        """A reply that follows the JSON schema."""
        ...
