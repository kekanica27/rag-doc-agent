from langchain_ollama import ChatOllama

class OllamaClient:
    def __init__(self, model, temperature, num_ctx=None):
        self.client = ChatOllama(
            model = model,
            temperature= temperature,
            num_ctx=num_ctx,
        )

    def invoke(self, prompt: str) -> str:
        response = self.client.invoke(prompt)
        return response.content
