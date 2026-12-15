import { useEffect, useRef, useState } from "react";
import { askAgent, loadThread, type Turn } from "./api";

export interface ChatTurn extends Turn {
  error?: string;
}

/**
 * Chat state for one conversation: loads its history, sends questions, applies streamed events.
 * With a document, the conversation is about that document only.
 */
export function useChat(threadId: string, documentId: string | null) {
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [busy, setBusy] = useState(false);
  const [loadError, setLoadError] = useState("");
  const running = useRef<AbortController | null>(null);
  const historyLoaded = useRef<Promise<unknown>>(Promise.resolve());

  useEffect(() => {
    let current = true;
    setTurns([]);
    setLoadError("");
    historyLoaded.current = loadThread(threadId)
      // A question asked before the history arrived must stay at the end.
      .then((history) => current && setTurns((asked) => [...history, ...asked]))
      .catch((error: Error) => current && setLoadError(error.message));
    return () => {
      current = false;
      running.current?.abort();
    };
  }, [threadId]);

  async function ask(question: string) {
    if (running.current) return;
    const controller = new AbortController();
    running.current = controller;
    setBusy(true);
    setTurns((all) => [...all, { question, answer: null, sources: [], steps: [], trace: [] }]);

    // Once stopped or switched to another conversation, late events are ignored.
    const update = (change: (turn: ChatTurn) => ChatTurn) => {
      if (!controller.signal.aborted) setTurns((all) => [...all.slice(0, -1), change(all[all.length - 1])]);
    };

    let finished = false;
    try {
      // Otherwise the history could already contain this question, and show it twice.
      await historyLoaded.current;
      for await (const event of askAgent(question, threadId, documentId, controller.signal)) {
        if (event.type === "token") {
          update((turn) => ({ ...turn, answer: (turn.answer ?? "") + event.text }));
        } else if (event.type === "step") {
          // Text written before a tool call is not the final answer.
          const step = { tool: event.tool, arguments: event.arguments };
          update((turn) => ({ ...turn, answer: null, steps: [...turn.steps, step] }));
        } else if (event.type === "trace") {
          const { type, ...entry } = event;
          update((turn) => ({ ...turn, trace: [...turn.trace, entry] }));
        } else if (event.type === "done") {
          finished = true;
          update((turn) => ({ ...turn, question, answer: event.answer, sources: event.sources, steps: event.steps }));
        } else {
          finished = true;
          update((turn) => ({ ...turn, error: event.detail }));
        }
      }
      if (!finished) throw new Error("The connection closed before the answer was complete.");
    } catch (error) {
      update((turn) => ({ ...turn, error: (error as Error).message }));
    } finally {
      running.current = null;
      setBusy(false);
    }
  }

  return { turns, busy, loadError, ask, stop: () => running.current?.abort() };
}

export type ChatState = ReturnType<typeof useChat>;
