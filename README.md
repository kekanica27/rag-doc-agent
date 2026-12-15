# Document Agent

A FastAPI application for asking questions about uploaded PDF and text documents. It provides direct document endpoints and a LangGraph agent that can list, search, summarize and compare the uploaded documents, with conversation summaries and SQLite checkpoint persistence. An MCP server offers document search to other clients.

## Requirements

- Python 3.12
- Ollama running locally with the configured model available
- Node.js 22 for the web interface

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

A fresh clone has no indexed documents; upload one with `POST /documents` (see below). The vector store (`chroma_db/`), uploads and SQLite databases are created at runtime and are not committed. Run commands from the project root so `.env` and relative paths resolve as expected.

## Run

```bash
uvicorn app.main:app --reload
```

The API is available at `http://127.0.0.1:8000`. Interactive API documentation is at `http://127.0.0.1:8000/docs`.

## Web interface

A React and TypeScript app in `frontend/`: upload and manage documents, and chat with the agent while its steps, answer and sources stream in. Build it once and FastAPI serves it at `http://127.0.0.1:8000` (restart the server after the first build):

```bash
cd frontend
npm install
npm run build
```

To work on the interface, keep FastAPI running and start the development server in a second terminal. It reloads on every change and passes API calls to port 8000:

```bash
cd frontend
npm run dev
```

Without a build, `/` opens the API documentation.

| File | Contents |
| --- | --- |
| `src/api.ts` | Typed API client and stream reader |
| `src/useChat.ts` | Conversation state |
| `src/Documents.tsx`, `src/Threads.tsx` | The sidebar: documents and earlier chats |
| `src/Chat.tsx`, `src/Trace.tsx` | The conversation and its debug view |
| `src/Preview.tsx` | PDF and TXT preview |
| `src/styles.css` | All styling; colours are variables at the top |

## Test

```bash
python -m pytest
```

The tests replace Ollama and the embedding model with fakes, so they run offline in a few seconds and do not touch your local databases.

## Document API

The local upload source accepts PDF and UTF-8 TXT files. Uploaded documents are stored under `data/uploads/`, metadata is stored in `documents.db`, and chunks are added to the existing Chroma collection with a stable document ID.

### `POST /documents`

Upload and index a document using multipart form field `file`. Files can be up to 20 MB (`MAX_UPLOAD_MB`):

```bash
curl -F "file=@notes.pdf" http://127.0.0.1:8000/documents
```

The response includes the generated document `id`, original name, source type, and indexed chunk count.

### `GET /documents` and `GET /documents/{document_id}`

List registered documents or retrieve one document's metadata.

### `GET /documents/{document_id}/file`

Returns the original PDF or TXT file for display in the browser.

### `PATCH /documents/{document_id}`

Renames a document. Send `{"name": "New name"}`; the original file extension is kept. Later searches and sources use the new name, while past conversations keep the old one.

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

Generate a summary from that document's indexed text. Documents too long for one prompt are summarized section by section and then combined. The result is stored, so repeat requests are immediate. The response includes source page references.

Document ingestion normalizes source files into a source document before parsing, chunking, and embedding. This keeps local upload handling separate from the shared RAG pipeline so a future Drive adapter can feed the same ingestion path.

## Endpoints

### `POST /agent/ask`

Uses the LangGraph agent, which chooses between these tools:

| Tool | Purpose |
| --- | --- |
| `list_documents` | Show which documents are available |
| `search_all_documents` | Find passages across every document, when the question names none |
| `search_documents` | Find passages in the named documents; names do not have to be exact |
| `summarize_document` | Summarize one whole document |
| `compare_documents` | Get passages on one topic from each of several documents |

A conversation can instead be about one document: send its ID as `document_id` with the first question. The thread remembers it, and the agent then has only `search_this_document` and `summarize_this_document`.

Supply a stable `thread_id` to continue a conversation; state is persisted in the configured SQLite checkpoint database (`checkpoint.db` by default).

```json
{
  "question": "What is the launch budget?",
  "thread_id": "conversation-1"
}
```

Returns the answer, the sources the tools used, and the tool calls the agent made. `page` is `null` when a whole document was summarized.

```json
{
  "answer": "...",
  "thread_id": "conversation-1",
  "sources": [{"document_name": "heron.txt", "page": 1}],
  "steps": [{"tool": "search_all_documents", "arguments": {"query": "launch budget"}}]
}
```

### `POST /agent/stream`

Takes the same request as `/agent/ask` and streams one JSON object per line as the agent works:

```json
{"type": "step", "tool": "search_all_documents", "arguments": {"query": "launch budget"}}
{"type": "trace", "kind": "model", "name": "gemma4:e4b", "text": "", "tool_calls": [], "seconds": 0.5, "at": 0.6}
{"type": "token", "text": "The "}
{"type": "done", "question": "...", "answer": "...", "sources": [], "steps": []}
```

`trace` lines carry each finished model call, tool result and history summary for the interface's debug view (some fields are left out above).

If the run fails, the last line is `{"type": "error", "detail": "..."}`.

### `GET /agent/threads`

Lists the stored conversations, the most recently used first, with `id`, `title` (the first question), `updated_at` and, for a conversation about one document, `document_id`.

### `GET /agent/threads/{thread_id}`

Returns the conversation so far as a list of questions with their answers, sources, steps and trace. `answer` is `null` when a run was interrupted.

### `DELETE /agent/threads/{thread_id}`

Deletes a conversation and everything stored for it.

## MCP server

Other MCP clients can list and search the uploaded documents through a stdio server:

```bash
python -m app.mcp_server.server
```

It opens the same database and vector store as the app. The app's own agent calls the same functions directly, so it does not need this server running.
