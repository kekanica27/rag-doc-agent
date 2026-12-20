import { useEffect, useState } from "react";
import { SectionHeading, useCollapsed } from "./Collapsible";
import { deleteThread, listThreads, type DocumentInfo, type ThreadInfo } from "./api";

interface Props {
  threads: ThreadInfo[] | null;
  onChange: (threads: ThreadInfo[]) => void;
  documents: DocumentInfo[] | null;
  threadId: string;
  busy: boolean;
  onOpen: (id: string) => void;
  onNew: () => void;
}

export default function Threads({ threads, onChange, documents, threadId, busy, onOpen, onNew }: Props) {
  const [error, setError] = useState("");
  const [collapsed, toggleCollapsed] = useCollapsed("chats");

  async function refresh() {
    try {
      onChange(await listThreads());
    } catch (error) {
      setError((error as Error).message);
    }
  }

  // A question that just finished may have started a thread or moved one to the top.
  useEffect(() => {
    if (!busy) refresh();
  }, [busy]);

  async function remove(thread: ThreadInfo) {
    if (!window.confirm(`Delete the chat “${thread.title}”?`)) return;
    setError("");
    try {
      await deleteThread(thread.id);
      if (thread.id === threadId) onNew();
    } catch (error) {
      setError((error as Error).message);
    }
    await refresh();
  }

  return (
    <section className={collapsed ? "threads collapsed" : "threads"} aria-label="Chats">
      <SectionHeading title="Chats" count={threads?.length ?? null} collapsed={collapsed} onToggle={toggleCollapsed} />
      {!collapsed && (
        <>
          {error && <p className="error" role="alert">{error}</p>}
          {threads?.length === 0 && <p className="hint">No chats yet.</p>}
          <ul>
            {threads?.map((thread) => (
              <li key={thread.id}>
                <button
                  type="button"
                  className="open"
                  title={thread.title}
                  aria-current={thread.id === threadId || undefined}
                  disabled={busy}
                  onClick={() => onOpen(thread.id)}
                >
                  <span>{thread.title}</span>
                  <small>
                    <time dateTime={thread.updated_at}>{formatTime(thread.updated_at)}</time>
                    {thread.document_id && ` · ${documents?.find(({ id }) => id === thread.document_id)?.name ?? "Deleted document"}`}
                  </small>
                </button>
                <button
                  type="button"
                  className="delete"
                  title="Delete chat"
                  aria-label={`Delete chat ${thread.title}`}
                  disabled={busy}
                  onClick={() => remove(thread)}
                >
                  <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 4l8 8M12 4l-8 8" /></svg>
                </button>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}

function formatTime(value: string): string {
  return new Date(value).toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}
