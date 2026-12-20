import { documentFileUrl, type DocumentInfo } from "./api";

export interface PreviewTarget {
  document: DocumentInfo;
  page: number | null;
}

export default function Preview({ target, onClose, closeLabel = "Close" }: {
  target: PreviewTarget;
  onClose: () => void;
  closeLabel?: string; // "Back to quiz" when opened from a quiz
}) {
  const { document, page } = target;
  // The browser's own PDF viewer reads these: the page to open, and no thumbnail strip.
  const viewer = /\.pdf$/i.test(document.name) ? `#page=${page ?? 1}&navpanes=0` : "";
  const url = documentFileUrl(document.id) + viewer;

  return (
    <section className="preview" aria-label={`Preview of ${document.name}`}>
      <header>
        <h2 title={`Preview of ${document.name}`}>Preview of {document.name}</h2>
        <a href={url} target="_blank" rel="noreferrer">Open in new tab</a>
        <button type="button" onClick={onClose}>{closeLabel}</button>
      </header>
      {/* The key reloads the viewer: changing only #page would not move an open PDF. */}
      <iframe key={url} src={url} title={document.name} />
    </section>
  );
}
