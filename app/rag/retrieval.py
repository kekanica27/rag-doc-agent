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

    # The id tells apart documents with the same name, so a citation opens the right one.
    sources = sorted(
        {
            (document.metadata["document_name"], document.metadata["page"], document.metadata.get("document_id"))
            for document, _ in results
        },
        key=lambda source: (source[0], source[1], source[2] or ""),
    )
    sources = [{"document_name": name, "page": page, "document_id": document_id} for name, page, document_id in sources]

    return {
        "chunks": chunk_distance,
        "context": context,
        "sources": sources,
    }
