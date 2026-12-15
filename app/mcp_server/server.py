"""MCP server that lets external clients search the uploaded documents.

The app's own agent calls the same functions in-process and does not need this server.
"""
from functools import lru_cache

from mcp.server.fastmcp import FastMCP

from app.config import settings
from app.documents import initialize_document_db
from app.documents import list_documents as list_document_records
from app.rag.ingestion import load_vector_store
from app.services import document_service
from app.services.document_service import DocumentLookupError

mcp = FastMCP("Document Agent")

get_vector_store = lru_cache(maxsize=1)(load_vector_store)


@mcp.tool()
def list_documents() -> list[dict]:
    """List the uploaded documents."""
    initialize_document_db(settings.document_db_path)
    return list_document_records(settings.document_db_path)


@mcp.tool()
def search_documents(query: str, document_names: list[str] | None = None) -> dict:
    """
    Find passages relevant to a question in the uploaded documents.
    Searches every document unless document_names is given.
    Returns the matching text and its source pages.
    """
    initialize_document_db(settings.document_db_path)
    try:
        return document_service.search_documents(query, get_vector_store(), settings.document_db_path, document_names)
    except DocumentLookupError as error:
        return {"context": str(error), "sources": [], "chunks": []}


if __name__ == "__main__":
    mcp.run(transport="stdio")
