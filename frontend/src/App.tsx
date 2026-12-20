import { useState } from "react";
import type { DocumentInfo, Source, ThreadInfo } from "./api";
import Chat from "./Chat";
import Documents from "./Documents";
import Preview from "./Preview";
import Quiz from "./Quiz";
import Summary from "./Summary";
import Threads from "./Threads";
import { useChat } from "./useChat";

export default function App() {
  const [threadId, setThreadId] = useState(() => localStorage.getItem("threadId") ?? crypto.randomUUID());
  const [documents, setDocuments] = useState<DocumentInfo[] | null>(null);
  // One panel beside the chat: a document's file at a page, its summary, or a quiz on it.
  const [panel, setPanel] = useState<{ kind: "preview" | "summary" | "quiz"; document: DocumentInfo; page: number | null; fromQuiz?: boolean } | null>(null);
  const [threads, setThreads] = useState<ThreadInfo[] | null>(null);
  // A chat about one document that has no questions yet, so the server does not know it.
  const [draft, setDraft] = useState<{ threadId: string; documentId: string } | null>(null);

  const scopeId = draft?.threadId === threadId
    ? draft.documentId
    : threads?.find((thread) => thread.id === threadId)?.document_id ?? null;
  const scope = documents?.find((document) => document.id === scopeId) ?? null;
  const chat = useChat(threadId, scope?.id ?? null);

  function openThread(id: string) {
    localStorage.setItem("threadId", id);
    setThreadId(id);
  }

  function openDocumentChat(document: DocumentInfo) {
    const id = crypto.randomUUID();
    setDraft({ threadId: id, documentId: document.id });
    openThread(id);
  }

  /**
   * The document a source comes from: by id, so documents with the same name are told apart and a renamed one
   * is still found. Older answers have no id; their source is found by name, when only one document has it.
   */
  function findSource(source: Source): DocumentInfo | null {
    if (source.document_id) return documents?.find((document) => document.id === source.document_id) ?? null;
    const matches = documents?.filter((document) => document.name === source.document_name) ?? [];
    return matches.length === 1 ? matches[0] : null;
  }

  // Looked up again on each render, so a rename shows and a deleted document closes.
  const shown = panel && documents?.find((document) => document.id === panel.document.id);

  return (
    <div className={shown ? "app previewing" : "app"}>
      <aside className="sidebar">
        <h1>Document Agent</h1>
        <Documents
          documents={documents}
          onChange={setDocuments}
          chatBusy={chat.busy}
          onPreview={(document) => setPanel({ kind: "preview", document, page: null })}
          onChat={openDocumentChat}
          onSummarize={(document) => setPanel({ kind: "summary", document, page: null })}
          onQuiz={(document) => setPanel({ kind: "quiz", document, page: null })}
        />
        <Threads
          threads={threads}
          onChange={setThreads}
          documents={documents}
          threadId={threadId}
          busy={chat.busy}
          onOpen={openThread}
          onNew={() => openThread(crypto.randomUUID())}
        />
      </aside>
      <Chat
        chat={chat}
        documentName={scope?.name ?? (scopeId && documents ? "a deleted document" : null)}
        onNewChat={() => openThread(crypto.randomUUID())}
        canOpen={(source) => findSource(source) !== null}
        onOpenSource={(source) => {
          const document = findSource(source);
          if (document) setPanel({ kind: "preview", document, page: source.page });
        }}
      />
      {shown && panel.kind === "preview" && (
        <Preview
          target={{ document: shown, page: panel.page }}
          closeLabel={panel.fromQuiz ? "Back to quiz" : "Close"}
          onClose={() => setPanel(panel.fromQuiz ? { kind: "quiz", document: shown, page: null } : null)}
        />
      )}
      {shown && panel.kind === "summary" && (
        <Summary
          document={shown}
          chatBusy={chat.busy}
          onChat={() => openDocumentChat(shown)}
          onClose={() => setPanel(null)}
        />
      )}
      {shown && panel.kind === "quiz" && (
        <Quiz
          document={shown}
          onOpenPage={(page) => setPanel({ kind: "preview", document: shown, page, fromQuiz: true })}
          onClose={() => setPanel(null)}
        />
      )}
    </div>
  );
}
