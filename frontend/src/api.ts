// Typed client for the FastAPI backend. Keep the types in step with app/schemas.py.

export interface DocumentInfo {
  id: string;
  name: string;
  created_at: string;
}

export interface Source {
  document_name: string;
  page: number | null; // null when the whole document was used
}

export interface Step {
  tool: string;
  arguments: Record<string, unknown>;
}

export interface Turn {
  question: string;
  answer: string | null; // null when the run was interrupted
  sources: Source[];
  steps: Step[];
}

export type AgentEvent =
  | ({ type: "step" } & Step)
  | { type: "token"; text: string }
  | ({ type: "done" } & Turn)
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

export async function loadThread(threadId: string): Promise<Turn[]> {
  return (await request(`/agent/threads/${threadId}`)).json();
}

/** Ask the agent and yield its steps and answer as they arrive. */
export async function* askAgent(question: string, threadId: string, signal: AbortSignal): AsyncGenerator<AgentEvent> {
  const response = await request("/agent/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, thread_id: threadId }),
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
