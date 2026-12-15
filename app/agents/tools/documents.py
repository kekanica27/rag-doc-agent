"""Document tools for the agent. Each returns text for the model and sources for the API response."""
from pathlib import Path
from typing import Annotated

from langchain_core.tools import BaseTool, tool
from langgraph.prebuilt import InjectedState

from app.config import settings
from app.documents import get_document, list_documents as list_document_records
from app.rag.llm_client import LLMClient
from app.services import document_service
from app.services.document_service import DocumentLookupError

NO_MATCH = "No relevant passages were found."
DOCUMENT_DELETED = "The document this conversation is about has been deleted."

# A conversation about one document gets only these. They take no document name, so the model cannot get it wrong.
ONE_DOCUMENT_TOOLS = {"search_this_document", "summarize_this_document"}


def create_document_tools(vector_store, db_path: Path, llm_client: LLMClient) -> list[BaseTool]:

    @tool
    def list_documents() -> str:
        """List the documents the user has uploaded, with their names and upload dates."""
        documents = list_document_records(db_path)
        if not documents:
            return "No documents have been uploaded yet."
        return "\n".join(f"- {d['name']} (id {d['id']}, uploaded {d['created_at']})" for d in documents)

    def search_everything(query: str) -> dict:
        return document_service.search_documents(query, vector_store, db_path, top_k=settings.all_documents_top_k)

    def summarize(document: dict):
        result = document_service.summarize_document(document, vector_store, db_path, llm_client)
        if result is None:
            return f"{document['name']} has no extractable text.", []
        return f"Summary of {document['name']}:\n{result['summary']}", [{"document_name": document["name"], "page": None}]

    @tool(response_format="content_and_artifact")
    def search_all_documents(query: str):
        """
        Find passages relevant to a question across every uploaded document.

        Use for any question when the user does not say which document to look in.
        """
        result = search_everything(query)
        return result["context"] or NO_MATCH, result["sources"]

    @tool(response_format="content_and_artifact")
    def search_documents(query: str, document_names: list[str]):
        """
        Find passages relevant to a question in the documents the user named.

        Use only when the user says which document to look in. Otherwise use search_all_documents.
        """
        try:
            result = document_service.search_documents(query, vector_store, db_path, document_names)
        except DocumentLookupError as error:
            # A wrong name should not leave the question unanswered.
            result = search_everything(query)
            return f"{error}\nAll documents were searched instead:\n\n{result['context'] or NO_MATCH}", result["sources"]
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
        return summarize(document)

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

    @tool(response_format="content_and_artifact")
    def search_this_document(query: str, state: Annotated[dict, InjectedState]):
        """Find passages relevant to a question in the document this conversation is about."""
        document = get_document(db_path, state.get("document_id", ""))
        if not document:
            return DOCUMENT_DELETED, []
        result = document_service.search_documents(query, vector_store, db_path, [document["id"]])
        return result["context"] or NO_MATCH, result["sources"]

    @tool(response_format="content_and_artifact")
    def summarize_this_document(state: Annotated[dict, InjectedState]):
        """Summarize the whole document this conversation is about. Use for a summary or overview, not a specific fact."""
        document = get_document(db_path, state.get("document_id", ""))
        return summarize(document) if document else (DOCUMENT_DELETED, [])

    return [
        list_documents, search_all_documents, search_documents, summarize_document, compare_documents,
        search_this_document, summarize_this_document,
    ]
