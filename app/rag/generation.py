
from app.rag.llm_client import LLMClient


def generate_answer(query, context, llm_client: LLMClient):

    prompt = f"""
    Answer the question using only the provided context.

    If the context does not contain enough information,
    explicitly state that you don't have enough information.

    Do not use external knowledge or make assumptions.

    Question:
    {query}

    Context:
    {context}

    Answer:  
    """

    return llm_client.invoke(prompt)
