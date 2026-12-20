from app.rag.generation import generate_answer
from app.rag.ingestion import load_pdf, split_pages, prepare_documents, create_vector_store, load_vector_store
from app.rag.ollama_client import OllamaClient
from app.rag.retrieval import retrieve_context
import logging
from app.config import settings
from app.rag.llm_client import LLMClient

logger = logging.getLogger(__name__)

class RetrievalError(Exception):
    pass


class GenerationError(Exception):
    pass

def retrieve_document(file_path, file_name):
    extracted_pdf = load_pdf(file_path)
    document_chunks = split_pages(extracted_pdf, file_name)
    documents = prepare_documents(document_chunks)
    return create_vector_store(documents)

def generate_response(question: str, vector_store, llm_client: LLMClient, top_k: int | None =None, threshold: float| None =None, filters=None, cut_off: bool = True):
    """
    Answer from the closest passages. threshold defaults to the configured cut-off; without the cut-off the
    top_k passages are used however far they are, for when the user chose the document.
    """
    if top_k is None:
        top_k = settings.default_top_k

    if not cut_off:
        threshold = None
    elif threshold is None:
        threshold = settings.retrieval_threshold

    try:
        context = retrieve_context(
            question,
            vector_store,
            top_k=top_k,
            threshold=threshold,
            filters=filters
        )
    except Exception as e:
        logger.exception("Document retrieval failed.")
        raise RetrievalError('Failed to retrieve document context') from e

    if not context["context"]:
        logger.info("No context found. Skipping LLM invocation.")
        return {
            "answer": "I don't have enough information to answer.",
            "sources": []
        }

    logger.info("Invoking LLM...")

    try:
        answer = generate_answer(question, context["context"], llm_client=llm_client)
    except Exception as e:
        logger.exception("Answer generation failed.")
        raise GenerationError('Failed to generate answer') from e

    return {
        "answer": answer,
        "sources": context["sources"]
    }


if __name__ == "__main__":

    question = "What is list in Python?"
    vector_store = load_vector_store()
    llm_client = OllamaClient(model=settings.ollama_model,temperature=settings.ollama_temperature)

    response = generate_response(question, vector_store, llm_client=llm_client)




