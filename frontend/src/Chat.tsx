import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import Markdown from "react-markdown";
import type { Source, Step } from "./api";
import Trace from "./Trace";
import type { ChatState, ChatTurn } from "./useChat";

interface Props {
  chat: ChatState;
  documentName: string | null; // set when the chat is about one document
  onNewChat: () => void;
  canOpen: (source: Source) => boolean;
  onOpenSource: (source: Source) => void;
}

export default function Chat({ chat, documentName, onNewChat, canOpen, onOpenSource }: Props) {
  const [question, setQuestion] = useState("");
  const [debug, setDebug] = useState(() => localStorage.getItem("debug") === "on");
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => {
    // Braces matter: newer browsers return a promise here, which React would take for a cleanup function.
    end.current?.scrollIntoView({ block: "end" });
  }, [chat.turns]);

  function toggleDebug(on: boolean) {
    localStorage.setItem("debug", on ? "on" : "off");
    setDebug(on);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!question.trim() || chat.busy) return;
    chat.ask(question.trim());
    setQuestion("");
  }

  return (
    <main className="chat">
      <header>
        <h2 title={documentName ?? undefined}>{documentName ? `Chat about ${documentName}` : "Chat"}</h2>
        <label className="debug">
          <input type="checkbox" checked={debug} onChange={(event) => toggleDebug(event.target.checked)} />
          Debug
        </label>
        <button type="button" onClick={onNewChat} disabled={chat.busy || (chat.turns.length === 0 && !documentName)}>
          New chat
        </button>
      </header>

      <div className="turns">
        {chat.loadError && <p className="error">{chat.loadError}</p>}
        {chat.turns.length === 0 && !chat.loadError && (
          <div className="empty">
            <h2>{documentName ? `Ask about ${documentName}` : "Ask your documents"}</h2>
            <p className="hint">
              {documentName
                ? "Answers come from this document only. Start a new chat to search all your documents."
                : "Ask anything, and all your documents are searched. To ask about only one, choose Chat next to it."}
            </p>
          </div>
        )}
        {chat.turns.map((turn, index) => (
          <TurnView
            key={index}
            turn={turn}
            running={chat.busy && index === chat.turns.length - 1}
            debug={debug}
            canOpen={canOpen}
            onOpenSource={onOpenSource}
          />
        ))}
        <div ref={end} />
      </div>

      <form onSubmit={submit}>
        <input
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder={documentName ? "Ask about this document" : "Ask about your documents"}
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

interface TurnProps extends Pick<Props, "canOpen" | "onOpenSource"> {
  turn: ChatTurn;
  running: boolean;
  debug: boolean;
}

function TurnView({ turn, running, debug, canOpen, onOpenSource }: TurnProps) {
  const names = documentNames(turn.sources);

  // A citation link opens the preview at the cited page; a document renamed or deleted since stays plain text.
  function citationLink({ href, children }: { href?: string; children?: ReactNode }) {
    const target = href?.match(/^#source:(\d+):(\d*)$/);
    if (!target) return <a href={href} target="_blank" rel="noreferrer">{children}</a>;
    const source = { document_name: names[Number(target[1])], page: target[2] ? Number(target[2]) : null };
    if (!source.document_name || !canOpen(source)) return <>{children}</>;
    return <button type="button" className="cite" onClick={() => onOpenSource(source)}>{children}</button>;
  }

  return (
    <article>
      <p className="question">{turn.question}</p>
      {debug && <Trace entries={turn.trace} />}
      {!debug && turn.steps.length > 0 && (
        <ul className="steps">
          {turn.steps.map((step, index) => <li key={index}>{describeStep(step)}</li>)}
        </ul>
      )}
      {turn.answer && (
        <div className="answer">
          <Markdown components={{ a: citationLink }}>{linkCitations(turn.answer, turn.sources)}</Markdown>
        </div>
      )}
      {running && !turn.answer && <p className="hint working" role="status">Working…</p>}
      {!running && !turn.answer && !turn.error && <p className="hint">No answer: this question was interrupted.</p>}
      {turn.error && <p className="error" role="alert">{turn.error}</p>}
      {/* The answer links its sources where it uses them; this lists every passage read, for debugging. */}
      {debug && turn.sources.length > 0 && (
        <ul className="sources" aria-label="Passages read">
          {turn.sources.map((source) => (
            <li key={describeSource(source)}>
              {canOpen(source) ? (
                <button type="button" onClick={() => onOpenSource(source)}>{describeSource(source)}</button>
              ) : (
                describeSource(source)
              )}
            </li>
          ))}
        </ul>
      )}
    </article>
  );
}

const escapeRegExp = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const stem = (name: string) => name.replace(/\.[^.]+$/, "");
/** The documents an answer used, longest name first so "plan v2.pdf" wins over "plan.pdf". Links refer to them by position. */
const documentNames = (sources: Source[]) =>
  [...new Set(sources.map((source) => source.document_name))].sort((a, b) => b.length - a.length);

/**
 * Turn the answer's citations into links to "#source:<document>:<page>". The agent is asked to cite as
 * (name.pdf, page 3), but forms such as `name.pdf` on page 3, or the name without its extension before a
 * page, are found too. Only documents the tools returned are linked; code blocks are left alone.
 */
function linkCitations(answer: string, sources: Source[]): string {
  const names = documentNames(sources);
  if (names.length === 0) return answer;
  const page = String.raw`(?:,\s*|\s+on\s+|\s+)(?:page|p\.)\s*(\d+)`;
  const full = names.map(escapeRegExp).join("|");
  const stems = names.map(stem).filter((s) => s.length > 3).map(escapeRegExp).join("|");
  // With its extension a name is linked even without a page; without it, only before a page, so common words stay plain.
  const stemBranch = stems ? String.raw`|(${stems})\1${page}` : "";
  const pattern = new RegExp(String.raw`([\x60"*]{0,2})(?:(${full})\1(?:${page})?${stemBranch})`, "gi");

  function link(match: string, _quote: string, name?: string, namePage?: string, stemName?: string, stemPage?: string) {
    const index = name
      ? names.findIndex((n) => n.toLowerCase() === name.toLowerCase())
      : names.findIndex((n) => stem(n).toLowerCase() === (stemName ?? "").toLowerCase());
    if (index < 0) return match;
    const pageNumber = namePage ?? stemPage ?? "";
    return `[${names[index]}${pageNumber ? `, page ${pageNumber}` : ""}](#source:${index}:${pageNumber})`;
  }

  return answer
    .split(/(\x60\x60\x60[\s\S]*?\x60\x60\x60)/)
    .map((part, index) => (index % 2 ? part : part.replace(pattern, link)))
    .join("");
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
    case "search_all_documents":
    case "search_this_document":
      return `Searched ${tool === "search_all_documents" ? "all documents" : "this document"} for “${args.query}”`;
    case "summarize_this_document":
      return "Summarized this document";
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
