# Document Agent

A Document Agent application for asking questions about uploaded PDF and text documents. It provides direct document endpoints and a LangGraph agent that can list, search, summarize and compare the uploaded documents, with conversation summaries and SQLite checkpoint persistence. An MCP server offers document search to other clients.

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

To add files from Google Drive, install [Google Drive for desktop](https://www.google.com/drive/download/). It shows your Drive in Finder (under **Locations**), so the upload area's file chooser can open Drive files directly, with no setup in the app. Google Docs, Sheets and Slides are only links there: download a Google Doc as PDF first (**File > Download > PDF**).

| File | Contents |
| --- | --- |
| `src/api.ts` | Typed API client and stream reader |
| `src/useChat.ts` | Conversation state |
| `src/Documents.tsx`, `src/Threads.tsx`, `src/Collapsible.tsx` | The sidebar: documents and earlier chats, in sections that fold |
| `src/Chat.tsx`, `src/Trace.tsx` | The conversation and its debug view |
| `src/Preview.tsx` | PDF and TXT preview |
| `src/Summary.tsx` | A document's stored summary, shown beside the chat without asking the agent |
| `src/Quiz.tsx` | A multiple-choice quiz on one document, with the score at the end. Each document's quiz is kept in the browser's local storage until a new one is generated |
| `src/styles.css` | All styling; colours are variables at the top |

## Test

```bash
python -m pytest
```

The tests replace Ollama and the embedding model with fakes, so they run offline in a few seconds and do not touch your local databases.

### Prompt tests

`evals/` holds prompt tests run with [promptfoo](https://www.promptfoo.dev): real questions to the agent with the real models, checked by rules or by a model acting as judge. They are not part of `pytest`; run them when you change the model, prompts, tools or retrieval settings. Ollama must be running. Once, install promptfoo:

```bash
cd evals
npm install
```

Then start the eval server in one terminal and run the tests in another, both from `evals/`:

```bash
npm run server   # the app on port 8001 with temporary storage and the three PDFs in evals/documents
npm run eval     # ask every test question and check the answers
npm run view     # optional: the results in the browser
```

The server never touches your own documents and chats, and deletes its storage when stopped with Ctrl+C. The PDFs hold invented facts, so a right answer can only come from them.

The server never touches your own documents and chats, and deletes its storage when stopped with Ctrl+C. The three PDFs hold invented facts, so a right answer can only come from them. Two are launch plans with the same structure, to catch answers that mix them up. To use another port than 8001, set `EVAL_PORT` for both commands, for example `EVAL_PORT=8002 npm run server`. A full run takes about nine minutes with `gemma4:e4b`.

Tests are in `evals/promptfooconfig.yaml`. Each asks `query` in a new chat, about one document when `document` is set. Every check has a `metric` name, so the results show a score per kind of check:

| Metric | Check | What it shows |
|---|---|---|
| `tool-call` | `javascript`, under `defaultTest` | The agent called one of the tools in the test's `metadata.tools`; `none` also accepts no call |
| `answer` | `llm-rubric` | A model judges the answer against a description: the right facts and nothing unrelated |
| `faithfulness` | `context-faithfulness` | Every claim in the answer comes from the passages the tools returned |
| `recall` | `context-recall` | The passages hold everything the expected answer needs |
| `relevance` | `context-relevance` | The share of returned sentences that are about the question. The search returns three passages for one fact, so it stays around 0.05; it is a score to compare runs and never fails |

The `context-*` checks read the tool results, which `evals/provider.py` takes from the chat's debug trace and passes on as `metadata.context`; the tool calls and sources are in `metadata.tools` and `metadata.sources`. The judge is `gemma4:e4b`, set under `defaultTest`. It is not always consistent, so rerun a failure before acting on it; a larger model judges more reliably.

promptfoo 0.120.19 is the newest that runs on Node 22.6; with Node 22.22 or later it can be updated. `evals/documents/make_test_pdfs.py` rebuilds the PDFs (`pip install reportlab`).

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

Ask a question scoped to one uploaded document. `top_k` is optional and defaults to `3`. The closest passages are always used, without the `RETRIEVAL_THRESHOLD` cut-off, because the document was chosen.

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
    {"document_name": "PYTHON_PROGRAMMING_NOTES.pdf", "page": 12, "document_id": "3f2b…"}
  ]
}
```

### `POST /documents/search`

Ask a question across several uploaded documents. Takes the same fields plus an optional `document_ids` list; without it, all uploaded documents are searched.

### `POST /documents/{document_id}/summary`

Generate a summary from that document's indexed text. Documents too long for one prompt are summarized section by section and then combined. The result is stored, so repeat requests are immediate. The response includes source page references.

### `GET /documents/{document_id}/quiz` and `POST /documents/{document_id}/quiz`

Multiple-choice questions to test what someone knows of a document. `GET` returns how many questions suit it: about one per two and a half pages, from 5 to 15, and at most one per passage.

```json
{"suggested_questions": 5, "max_questions": 6}
```

`POST` with `{"questions": 5}` (1 to 20) writes a new quiz each time. The passages are spread across the document, and the model writes the questions three at a time with Ollama's JSON output. It writes the correct answer and three wrong ones as separate fields, since small models often point at the wrong option when asked for its position. The server drops questions without four different answers and shuffles the options. Expect about a minute for ten questions with `gemma4:e4b`.

```json
{
  "document_id": "…",
  "questions": [
    {
      "question": "How many lakes host the demo days?",
      "options": ["Seven lakes", "Six lakes", "Five lakes", "Four lakes"],
      "answer": 1,
      "explanation": "The document plans demo days at six lakes.",
      "page": 2
    }
  ]
}
```

`answer` is the position of the correct option. Fewer questions can come back than were asked for, if some fail the checks.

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
| `compare_documents` | Compare documents on one topic (passages from each) or as a whole (their summaries). Without names it compares all uploaded documents |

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
  "sources": [{"document_name": "heron.txt", "page": 1, "document_id": "8c1d…"}],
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
