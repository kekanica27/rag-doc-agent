import { useEffect, useState } from "react";
import type { DocumentInfo, Source, ThreadInfo } from "./api";
import Chat from "./Chat";
import Documents from "./Documents";
import Preview, { type PreviewTarget } from "./Preview";
import Threads from "./Threads";
import { useChat } from "./useChat";

export default function App() {
  const [threadId, setThreadId] = useState(() => localStorage.getItem("threadId") ?? crypto.randomUUID());
  const [documents, setDocuments] = useState<DocumentInfo[] | null>(null);
  const [preview, setPreview] = useState<PreviewTarget | null>(null);
  const [threads, setThreads] = useState<ThreadInfo[] | null>(null);
  // A chat about one document that has no questions yet, so the server does not know it.
  const [draft, setDraft] = useState<{ threadId: string; documentId: string } | null>(null);
  const [queued, setQueued] = useState("");

  const scopeId = draft?.threadId === threadId
    ? draft.documentId
    : threads?.find((thread) => thread.id === threadId)?.document_id ?? null;
  const scope = documents?.find((document) => document.id === scopeId) ?? null;
  const chat = useChat(threadId, scope?.id ?? null);

  // Runs after useChat has moved to the new chat.
  useEffect(() => {
    if (!queued) return;
    setQueued("");
    chat.ask(queued);
  }, [queued]);

  function openThread(id: string) {
    localStorage.setItem("threadId", id);
    setThreadId(id);
  }

  function openDocumentChat(document: DocumentInfo) {
    const id = crypto.randomUUID();
    setDraft({ threadId: id, documentId: document.id });
    openThread(id);
  }

  function summarize(document: DocumentInfo) {
    const question = `Summarize the document "${document.name}".`;
    if (scopeId && scopeId !== document.id) {
      // The current chat can only read its own document.
      openDocumentChat(document);
      setQueued(question);
    } else {
      chat.ask(question);
    }
  }

  /** Sources carry only a name, so one that was renamed, deleted or is not unique cannot be opened. */
  function findSource(source: Source): DocumentInfo | null {
    const matches = documents?.filter((document) => document.name === source.document_name) ?? [];
    return matches.length === 1 ? matches[0] : null;
  }

  // Looked up again on each render, so a rename shows and a deleted document closes.
  const previewed = preview && documents?.find((document) => document.id === preview.document.id);

  return (
    <div className={previewed ? "app previewing" : "app"}>
      <aside className="sidebar">
        <h1>Document Agent</h1>
        <Documents
          documents={documents}
          onChange={setDocuments}
          chatBusy={chat.busy}
          onPreview={(document) => setPreview({ document, page: null })}
          onChat={openDocumentChat}
          onSummarize={summarize}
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
          if (document) setPreview({ document, page: source.page });
        }}
      />
      {previewed && <Preview target={{ document: previewed, page: preview.page }} onClose={() => setPreview(null)} />}
    </div>
  );
}
