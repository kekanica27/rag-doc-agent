def retrieve_context(query, vector_store, top_k=3, threshold=1, filters=None):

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
