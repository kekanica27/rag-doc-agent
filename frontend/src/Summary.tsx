import { useEffect, useState } from "react";
import Markdown from "react-markdown";
import { getSummary, type DocumentInfo } from "./api";

/** The document's saved summary, shown beside the chat and kept out of the conversation. */
export default function Summary({ document, chatBusy, onChat, onClose }: {
  document: DocumentInfo;
  chatBusy: boolean;
  onChat: () => void;
  onClose: () => void;
}) {
  const [summary, setSummary] = useState<string | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let current = true;
    setSummary(null);
    setError("");
    getSummary(document.id).then(
      (result) => current && setSummary(result.summary),
      (reason: Error) => current && setError(reason.message),
    );
    return () => { current = false; };
  }, [document.id]);

  return (
    <section className="preview summary" aria-label={`Summary of ${document.name}`} aria-busy={!summary && !error}>
      <header>
        <h2 title={`Summary of ${document.name}`}>Summary of {document.name}</h2>
        <button type="button" disabled={chatBusy} onClick={onChat}>Chat about it</button>
        <button type="button" onClick={onClose}>Close</button>
      </header>
      <div className="summary-body">
        {error && <p className="error" role="alert">{error}</p>}
        {!summary && !error && (
          <p className="hint">Writing the summary. The first time can take several minutes for a long document; after that it opens at once.</p>
        )}
        {summary && <div className="answer"><Markdown>{summary}</Markdown></div>}
      </div>
    </section>
  );
}
