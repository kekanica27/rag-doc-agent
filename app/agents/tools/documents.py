"""Document tools for the agent. Each returns text for the model and sources for the API response."""
from pathlib import Path

from langchain_core.tools import BaseTool, tool

from app.documents import list_documents as list_document_records
from app.rag.llm_client import LLMClient
from app.services import document_service
from app.services.document_service import DocumentLookupError

NO_MATCH = "No relevant passages were found."


def create_document_tools(vector_store, db_path: Path, llm_client: LLMClient) -> list[BaseTool]:

    @tool
    def list_documents() -> str:
        """List the documents the user has uploaded, with their names and upload dates."""
        documents = list_document_records(db_path)
        if not documents:
            return "No documents have been uploaded yet."
        return "\n".join(f"- {d['name']} (id {d['id']}, uploaded {d['created_at']})" for d in documents)

    @tool(response_format="content_and_artifact")
    def search_documents(query: str, document_names: list[str] | None = None):
        """
        Find passages relevant to a question in the uploaded documents.

        Use for specific questions about document content. Leave document_names empty
        to search every document, or name documents to search only those.
        """
        try:
            result = document_service.search_documents(query, vector_store, db_path, document_names)
        except DocumentLookupError as error:
            return str(error), []
        return result["context"] or NO_MATCH, result["sources"]

    @tool(response_format="content_and_artifact")
    def summarize_document(document_name: str):
        """
        Summarize one whole document.

        Use when the user asks for a summary or overview, not for a specific fact.
        """
        try:
            document = document_service.resolve_document(db_path, document_name)
        except DocumentLookupError as error:
            return str(error), []
        result = document_service.summarize_document(document, vector_store, db_path, llm_client)
        if result is None:
            return f"{document['name']} has no extractable text.", []
        return f"Summary of {document['name']}:\n{result['summary']}", [{"document_name": document["name"], "page": None}]

    @tool(response_format="content_and_artifact")
    def compare_documents(document_names: list[str], topic: str):
        """
        Get passages about one topic from each of two or more documents, to compare them.

        Use when the user asks how documents differ or agree on something. To compare
        documents as a whole, call summarize_document for each one instead.
        """
        try:
            documents = [document_service.resolve_document(db_path, name) for name in document_names]
        except DocumentLookupError as error:
            return str(error), []
        unique = {document["id"]: document for document in documents}
        if len(unique) < 2:
            return "Name at least two different documents to compare.", []

        # Searching one document at a time stops the closest match from crowding out the others.
        sections, sources = [], []
        for document in unique.values():
            result = document_service.search_documents(topic, vector_store, db_path, [document["id"]], top_k=2)
            sections.append(f"## {document['name']}\n{result['context'] or NO_MATCH}")
            sources.extend(result["sources"])
        return "\n\n".join(sections), sources

    return [list_documents, search_documents, summarize_document, compare_documents]
