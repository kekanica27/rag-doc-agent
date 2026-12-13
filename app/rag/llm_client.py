from typing import Protocol, Any


class LLMClient(Protocol):
    def invoke(self, prompt: str) -> Any:
        pass
