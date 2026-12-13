# FastAPI_RAG

A FastAPI application for asking questions about a local PDF collection. It provides a direct retrieval endpoint and a LangGraph agent endpoint with MCP document search, calculator tools, conversation summaries, and SQLite checkpoint persistence.

## Requirements

- Python 3.12
- Ollama running locally with the configured model available

## Setup

From the project root, create and activate a virtual environment, then install the pinned dependencies:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Install and start Ollama separately, then download the default model:

```bash
ollama pull gemma4:12b
```

The app reads optional settings from `.env`. To change a default, copy the example file and edit it:

```bash
cp .env.example .env
```

A fresh clone has no indexed documents; upload one with `POST /documents` (see below). The vector store (`chroma_db/`), uploads and SQLite databases are created at runtime and are not committed. The agent starts the `python_docs` MCP server as a local subprocess when the application starts. Run commands from the project root so `.env` and relative paths resolve as expected.

## Run

```bash
uvicorn app.main:app --reload
```

The API is available at `http://127.0.0.1:8000`. Interactive API documentation is at `http://127.0.0.1:8000/docs`.

## Test

```bash
python -m pytest
```

The tests replace Ollama, the embedding model and the MCP server with fakes, so they run offline in a few seconds and do not touch your local databases.

## Document API

The local upload source accepts PDF and UTF-8 TXT files. Uploaded documents are stored under `data/uploads/`, metadata is stored in `documents.db`, and chunks are added to the existing Chroma collection with a stable document ID.

### `POST /documents`

Upload and index a document using multipart form field `file`:

```bash
curl -F "file=@notes.pdf" http://127.0.0.1:8000/documents
```

The response includes the generated document `id`, original name, source type, and indexed chunk count.

### `GET /documents` and `GET /documents/{document_id}`

List registered documents or retrieve one document's metadata.

### `DELETE /documents/{document_id}`

Removes the document's chunks from Chroma, its local file, and its metadata.

### `POST /documents/{document_id}/ask`

Ask a question scoped to one uploaded document. `top_k` is optional and defaults to `3`.

```json
{
  "question": "How are functions defined in Python?",
  "top_k": 3
}
```

Returns an answer and its source pages:

```json
{
  "answer": "...",
  "sources": [
    {"document_name": "PYTHON_PROGRAMMING_NOTES.pdf", "page": 12}
  ]
}
```

### `POST /documents/search`

Ask a question across several uploaded documents. Takes the same fields plus an optional `document_ids` list; without it, all uploaded documents are searched.

### `POST /documents/{document_id}/summary`

Generate a summary from that document's indexed text. The response includes source page references.

Document ingestion normalizes source files into a source document before parsing, chunking, and embedding. This keeps local upload handling separate from the shared RAG pipeline so a future Drive adapter can feed the same ingestion path.

## Endpoints

### `POST /agent/ask`

Uses the LangGraph agent, which can call the MCP `document_search` tool and local calculator tools. Supply a stable `thread_id` to continue a conversation; state is persisted in the configured SQLite checkpoint database (`checkpoint.db` by default).

```json
{
  "question": "How are functions defined in Python?",
  "thread_id": "conversation-1"
}
```

Returns the answer and thread ID:

```json
{
  "answer": "...",
  "thread_id": "conversation-1"
}
```
