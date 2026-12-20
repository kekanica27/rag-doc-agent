// Typed client for the FastAPI backend. Keep the types in step with app/schemas.py.

export interface DocumentInfo {
  id: string;
  name: string;
  created_at: string;
}

export interface Source {
  document_name: string;
  page: number | null; // null when the whole document was used
  document_id?: string | null; // missing in answers saved before ids were kept
}

export interface Step {
  tool: string;
  arguments: Record<string, unknown>;
}

/** One message behind an answer. `at` is known only for answers streamed in this session. */
export interface TraceEntry {
  kind: "model" | "tool" | "summary" | "app"; // "app": a search added because the model did not look
  name: string | null;
  text: string;
  tool_calls: Step[];
  status: string | null;
  seconds: number | null;
  input_tokens: number | null;
  output_tokens: number | null;
  at: number | null;
}

export interface ThreadInfo {
  id: string;
  title: string;
  updated_at: string;
  document_id: string | null; // set when the chat is about one document
}

export interface Turn {
  question: string;
  answer: string | null; // null when the run was interrupted
  sources: Source[];
  steps: Step[];
  trace: TraceEntry[];
}

export type AgentEvent =
  | ({ type: "step" } & Step)
  | { type: "token"; text: string }
  | ({ type: "trace" } & TraceEntry)
  | ({ type: "done" } & Omit<Turn, "trace">)
  | { type: "error"; detail: string };

async function request(path: string, init?: RequestInit): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(path, init);
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new Error("The server can't be reached. Is it running?");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(typeof body?.detail === "string" ? body.detail : `Request failed (${response.status})`);
  }
  return response;
}

export async function listDocuments(): Promise<DocumentInfo[]> {
  return (await request("/documents")).json();
}

export function documentFileUrl(id: string): string {
  return `/documents/${id}/file`;
}

export async function uploadDocument(file: File): Promise<void> {
  const body = new FormData();
  body.append("file", file);
  await request("/documents", { method: "POST", body });
}

export async function renameDocument(id: string, name: string): Promise<void> {
  await request(`/documents/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name }),
  });
}

export async function deleteDocument(id: string): Promise<void> {
  await request(`/documents/${id}`, { method: "DELETE" });
}

export interface DocumentSummary {
  summary: string;
  sources: Source[];
}

// The server keeps each summary after writing it, and this keeps it for the page, so opening one again is instant.
// A request still running is shared, so clicking again while the summary is being written does not start another.
const summaries = new Map<string, Promise<DocumentSummary>>();

export function getSummary(id: string): Promise<DocumentSummary> {
  let summary = summaries.get(id);
  if (!summary) {
    summary = request(`/documents/${id}/summary`, { method: "POST" }).then((response) => response.json());
    summaries.set(id, summary);
    // A failed request is not kept, so it can be tried again.
    summary.catch(() => summaries.delete(id));
  }
  return summary;
}

export async function listThreads(): Promise<ThreadInfo[]> {
  return (await request("/agent/threads")).json();
}

export async function deleteThread(id: string): Promise<void> {
  await request(`/agent/threads/${encodeURIComponent(id)}`, { method: "DELETE" });
}

export async function loadThread(threadId: string): Promise<Turn[]> {
  return (await request(`/agent/threads/${encodeURIComponent(threadId)}`)).json();
}

/** Ask the agent and yield its steps and answer as they arrive. */
export async function* askAgent(
  question: string,
  threadId: string,
  documentId: string | null,
  signal: AbortSignal,
): AsyncGenerator<AgentEvent> {
  const response = await request("/agent/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, thread_id: threadId, document_id: documentId }),
    signal,
  });

  // The server sends one JSON object per line, but a network chunk can end mid-line.
  const reader = response.body!.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop()!;
    for (const line of lines) if (line) yield JSON.parse(line);
  }
}

export interface QuizQuestion {
  question: string;
  options: string[];
  answer: number; // the position of the correct option
  explanation: string;
  page: number | null;
}

export async function getQuizSize(id: string): Promise<{ suggested_questions: number; max_questions: number }> {
  return (await request(`/documents/${id}/quiz`)).json();
}

export async function createQuiz(id: string, questions: number): Promise<QuizQuestion[]> {
  const response = await request(`/documents/${id}/quiz`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ questions }),
  });
  return (await response.json()).questions;
}
