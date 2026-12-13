import { useEffect, useRef, useState, type FormEvent } from "react";
import Markdown from "react-markdown";
import type { Source, Step } from "./api";
import type { ChatState, ChatTurn } from "./useChat";

interface Props {
  chat: ChatState;
  onNewChat: () => void;
}

export default function Chat({ chat, onNewChat }: Props) {
  const [question, setQuestion] = useState("");
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => {
    // Braces matter: newer browsers return a promise here, which React would take for a cleanup function.
    end.current?.scrollIntoView({ block: "end" });
  }, [chat.turns]);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!question.trim() || chat.busy) return;
    chat.ask(question.trim());
    setQuestion("");
  }

  return (
    <main className="chat">
      <header>
        <h2>Chat</h2>
        <button type="button" onClick={onNewChat} disabled={chat.busy || chat.turns.length === 0}>
          New chat
        </button>
      </header>

      <div className="turns">
        {chat.loadError && <p className="error">{chat.loadError}</p>}
        {chat.turns.length === 0 && !chat.loadError && (
          <div className="empty">
            <h2>Ask your documents</h2>
            <p className="hint">Upload a document, then ask about it, request a summary, or compare two documents.</p>
          </div>
        )}
        {chat.turns.map((turn, index) => (
          <TurnView key={index} turn={turn} running={chat.busy && index === chat.turns.length - 1} />
        ))}
        <div ref={end} />
      </div>

      <form onSubmit={submit}>
        <input
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder="Ask about your documents"
          aria-label="Question"
        />
        {chat.busy ? (
          <button type="button" onClick={chat.stop}>Stop</button>
        ) : (
          <button type="submit" className="primary" disabled={!question.trim()}>Ask</button>
        )}
      </form>
    </main>
  );
}

function TurnView({ turn, running }: { turn: ChatTurn; running: boolean }) {
  return (
    <article>
      <p className="question">{turn.question}</p>
      {turn.steps.length > 0 && (
        <ul className="steps">
          {turn.steps.map((step, index) => <li key={index}>{describeStep(step)}</li>)}
        </ul>
      )}
      {turn.answer && <div className="answer"><Markdown>{turn.answer}</Markdown></div>}
      {running && !turn.answer && <p className="hint working" role="status">Working…</p>}
      {!running && !turn.answer && !turn.error && <p className="hint">No answer: this question was interrupted.</p>}
      {turn.error && <p className="error" role="alert">{turn.error}</p>}
      {turn.sources.length > 0 && (
        <ul className="sources" aria-label="Sources">
          {turn.sources.map((source) => <li key={describeSource(source)}>{describeSource(source)}</li>)}
        </ul>
      )}
    </article>
  );
}

function describeSource({ document_name, page }: Source): string {
  return page === null ? document_name : `${document_name}, p. ${page}`;
}

/** Add a case here for each new agent tool; unknown tools show their name. */
function describeStep({ tool, arguments: args }: Step): string {
  const names = Array.isArray(args.document_names) ? args.document_names.join(", ") : "";
  switch (tool) {
    case "list_documents":
      return "Listed documents";
    case "search_documents":
      return `Searched ${names || "all documents"} for “${args.query}”`;
    case "summarize_document":
      return `Summarized ${args.document_name}`;
    case "compare_documents":
      return `Compared ${names} on “${args.topic}”`;
    default:
      return tool;
  }
}
