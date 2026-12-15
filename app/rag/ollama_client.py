from langchain_ollama import ChatOllama

class OllamaClient:
    def __init__(self, model, temperature, num_ctx=None):
        self.client = ChatOllama(
            model = model,
            temperature= temperature,
            num_ctx=num_ctx,
            # Thinking first roughly doubles the time to summarize and is not needed to pick a tool.
            reasoning=False,
        )

    def invoke(self, prompt: str) -> str:
        response = self.client.invoke(prompt)
        return response.content
