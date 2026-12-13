import { useEffect, useState, type DragEvent } from "react";
import { deleteDocument, listDocuments, uploadDocument, type DocumentInfo } from "./api";

interface Props {
  chatBusy: boolean;
  onSummarize: (name: string) => void;
}

export default function Documents({ chatBusy, onSummarize }: Props) {
  const [documents, setDocuments] = useState<DocumentInfo[] | null>(null);
  const [uploading, setUploading] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const [dragging, setDragging] = useState(false);

  async function refresh() {
    try {
      setDocuments(await listDocuments());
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
    } catch (error) {
      setErrors([(error as Error).message]);
    }
    await refresh();
  }

  function drop(event: DragEvent) {
    event.preventDefault();
    setDragging(false);
    upload([...event.dataTransfer.files]);
  }

  return (
    <aside className="documents">
      <h1>Document Agent</h1>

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
        {uploading ? `Indexing ${uploading}…` : "Drop PDF or TXT files here, or click to choose"}
      </label>

      {errors.map((error, index) => <p key={index} className="error" role="alert">{error}</p>)}

      {documents?.length === 0 && <p className="hint">No documents yet.</p>}
      <ul>
        {documents?.map((document) => (
          <li key={document.id}>
            <span title={document.name}>{document.name}</span>
            <div>
              <button type="button" disabled={chatBusy} onClick={() => onSummarize(document.name)}>Summarize</button>
              <button type="button" aria-label={`Delete ${document.name}`} onClick={() => remove(document)}>Delete</button>
            </div>
          </li>
        ))}
      </ul>
    </aside>
  );
}
