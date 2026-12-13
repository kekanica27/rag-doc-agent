from mcp.server.fastmcp import FastMCP

from app.rag.ingestion import load_vector_store
from app.rag.retrieval import retrieve_context

mcp = FastMCP("Python Documentation Server")

vector_store = load_vector_store()

@mcp.tool()
def document_search(query: str):
    """
    Search the Python programming notes for relevant information.
    Use this tool when a user asks a question about the document.
    Returns relevant context and source pages.
    """
    return retrieve_context(query, vector_store)


if __name__ == "__main__":
    mcp.run(transport="stdio")


