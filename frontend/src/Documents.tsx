import { useEffect, useState, type DragEvent, type FormEvent } from "react";
import { SectionHeading, useCollapsed } from "./Collapsible";
import { forgetQuiz } from "./Quiz";
import { deleteDocument, listDocuments, renameDocument, uploadDocument, type DocumentInfo } from "./api";

interface Props {
  documents: DocumentInfo[] | null;
  onChange: (documents: DocumentInfo[]) => void;
  chatBusy: boolean;
  onPreview: (document: DocumentInfo) => void;
  onChat: (document: DocumentInfo) => void;
  onSummarize: (document: DocumentInfo) => void;
  onQuiz: (document: DocumentInfo) => void;
}

export default function Documents({ documents, onChange, chatBusy, onPreview, onChat, onSummarize, onQuiz }: Props) {
  const [uploading, setUploading] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const [dragging, setDragging] = useState(false);
  const [editing, setEditing] = useState<{ id: string; name: string } | null>(null);
  const [expanded, setExpanded] = useState<string | null>(null); // the one document showing its actions
  const [collapsed, toggleCollapsed] = useCollapsed("documents");

  async function refresh() {
    try {
      onChange(await listDocuments());
    } catch (error) {
      setErrors((all) => [...all, (error as Error).message]);
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  async function upload(files: File[]) {
    if (uploading) return;
    setErrors([]);
    for (const file of files) {
      setUploading(file.name);
      try {
        await uploadDocument(file);
      } catch (error) {
        setErrors((all) => [...all, `${file.name}: ${(error as Error).message}`]);
      }
    }
    setUploading("");
    await refresh();
  }

  async function remove(document: DocumentInfo) {
    if (!window.confirm(`Delete ${document.name}?`)) return;
    setErrors([]);
    try {
      await deleteDocument(document.id);
      forgetQuiz(document.id);
    } catch (error) {
      setErrors([(error as Error).message]);
    }
    await refresh();
  }

  async function rename(event: FormEvent) {
    event.preventDefault();
    if (!editing?.name.trim()) return;
    setErrors([]);
    try {
      await renameDocument(editing.id, editing.name.trim());
      setEditing(null);
    } catch (error) {
      setErrors([(error as Error).message]); // the field stays open, so the new name is not lost
    }
    await refresh();
  }

  function drop(event: DragEvent) {
    event.preventDefault();
    setDragging(false);
    upload([...event.dataTransfer.files]);
  }

  return (
    <section className={collapsed ? "documents collapsed" : "documents"} aria-label="Documents">
      <SectionHeading title="Documents" count={documents?.length ?? null} collapsed={collapsed} onToggle={toggleCollapsed} />
      {!collapsed && (
        <>

          <label
            className={dragging ? "dropzone dragging" : "dropzone"}
            onDragOver={(event) => {
              event.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={drop}
          >
            <input
              type="file"
              accept=".pdf,.txt"
              multiple
              disabled={uploading !== ""}
              onChange={(event) => {
                upload([...(event.target.files ?? [])]);
                event.target.value = ""; // lets the same file be chosen again
              }}
            />
            {uploading ? `Indexing ${uploading}…` : "Drop PDF or TXT files, or click to upload"}
          </label>

          {errors.map((error, index) => <p key={index} className="error" role="alert">{error}</p>)}

          {documents?.length === 0 && <p className="hint">No documents yet.</p>}
          <ul>
            {documents?.map((document) => (
              <li key={document.id} className={expanded === document.id ? "expanded" : undefined}>
                {editing?.id === document.id ? (
                  <form onSubmit={rename}>
                    <span className="file" aria-hidden="true">{document.name.split(".").pop()?.toUpperCase()}</span>
                    <input
                      autoFocus
                      aria-label={`New name for ${document.name}`}
                      maxLength={190}
                      value={editing.name}
                      onChange={(event) => setEditing({ id: document.id, name: event.target.value })}
                      onKeyDown={(event) => event.key === "Escape" && setEditing(null)}
                    />
                    <div>
                      <button type="submit" className="primary" disabled={!editing.name.trim()}>Save</button>
                      <button type="button" onClick={() => setEditing(null)}>Cancel</button>
                    </div>
                  </form>
                ) : (
                  <>
                    <button
                      type="button"
                      className="row"
                      title={document.name}
                      aria-expanded={expanded === document.id}
                      onClick={() => setExpanded(expanded === document.id ? null : document.id)}
                    >
                      <span className="file" aria-hidden="true">{document.name.split(".").pop()?.toUpperCase()}</span>
                      <span className="name">{document.name}</span>
                    </button>
                    <button
                      type="button"
                      className="icon"
                      title="Rename document"
                      aria-label={`Rename ${document.name}`}
                      // The server keeps the extension, so only the rest is edited.
                      onClick={() => setEditing({ id: document.id, name: document.name.replace(/\.[^.]+$/, "") })}
                    >
                      <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M10.5 3.5l2 2M3 13l.6-2.6 7.4-7.4 2 2-7.4 7.4z" /></svg>
                    </button>
                    <button
                      type="button"
                      className="icon delete"
                      title="Delete document"
                      aria-label={`Delete ${document.name}`}
                      onClick={() => remove(document)}
                    >
                      <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 4l8 8M12 4l-8 8" /></svg>
                    </button>
                    {expanded === document.id && (
                      <div className="actions">
                        <button
                          type="button"
                          title="Start a chat about this document only"
                          aria-label={`Chat about ${document.name}`}
                          disabled={chatBusy}
                          onClick={() => onChat(document)}
                        >
                          Chat
                        </button>
                        <button type="button" aria-label={`Preview ${document.name}`} onClick={() => onPreview(document)}>Preview</button>
                        <button type="button" aria-label={`Summary of ${document.name}`} onClick={() => onSummarize(document)}>Summary</button>
                        <button type="button" aria-label={`Quiz on ${document.name}`} onClick={() => onQuiz(document)}>Quiz</button>
                      </div>
                    )}
                  </>
                )}
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
