from langchain_ollama import ChatOllama

class OllamaClient:
    def __init__(self, model, temperature):
        self.client = ChatOllama(
            model = model,
            temperature= temperature
        )

    def invoke(self, prompt: str) -> str:
        response = self.client.invoke(prompt)
        return response.content
