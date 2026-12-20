def retrieve_context(query: str, vector_store, *, top_k: int = 3, threshold: float | None, filters: dict | None = None) -> dict:
    """
    The top_k passages closest to the query, as context text, their distances and sources.

    threshold is the largest distance kept; None keeps the top_k however far they are.
    It has no default, so a caller cannot forget it: use settings.retrieval_threshold.
    """

    results = vector_store.similarity_search_with_score(
        query=query,
        k=top_k,
        filter=filters
    )

    if threshold is not None:
        results = [result for result in results if result[1] <= threshold]

    context = "\n\n---\n\n".join(
        f"[{document.metadata['document_name']}, page {document.metadata['page']}]\n{document.page_content}"
        for document, _ in results
    )

    chunk_distance = [
        {
            "chunk_id": document.metadata["chunk_id"],
            "distance": score
        }
        for document, score in results
    ]

    sources = sorted({
        (document.metadata["document_name"], document.metadata["page"])
        for document, _ in results
    })
    sources = [{"document_name": name, "page": page} for name, page in sources]

    return {
        "chunks": chunk_distance,
        "context": context,
        "sources": sources,
    }
