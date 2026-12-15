import type { TraceEntry } from "./api";

/** Debug view: every model call, tool result and history summary behind one answer. */
export default function Trace({ entries }: { entries: TraceEntry[] }) {
  if (entries.length === 0) return <p className="hint">No messages to debug yet.</p>;
  return (
    <ol className="trace" aria-label="Debug messages">
      {entries.map((entry, index) => (
        <li key={index}>
          <details>
            <summary>
              <strong>{title(entry)}</strong>
              <span className={entry.status === "error" ? "failed" : undefined}>{facts(entry)}</span>
            </summary>
            {entry.tool_calls.map((call, position) => (
              <pre key={position}>{`${call.tool}(${JSON.stringify(call.arguments, null, 2)})`}</pre>
            ))}
            {(entry.text || entry.tool_calls.length === 0) && <pre>{entry.text || "(empty)"}</pre>}
          </details>
        </li>
      ))}
    </ol>
  );
}

function title({ kind, name, tool_calls }: TraceEntry): string {
  if (kind === "summary") return "History summarized";
  if (kind === "app") return "Search added by the app: the model answered without looking";
  if (kind === "tool") return `Result: ${name ?? "unknown tool"}`;
  return tool_calls.length > 0 ? `Model called ${tool_calls.map((call) => call.tool).join(", ")}` : "Model answered";
}

function facts(entry: TraceEntry): string {
  return [
    entry.kind === "model" && entry.name,
    entry.status,
    entry.seconds !== null && `took ${entry.seconds.toFixed(1)} s`,
    entry.input_tokens !== null && `${entry.input_tokens} tokens in, ${entry.output_tokens ?? 0} out`,
    entry.at !== null && `finished at ${entry.at.toFixed(1)} s`,
  ]
    .filter(Boolean)
    .join(" · ");
}
