import { useState } from "react";
import Chat from "./Chat";
import Documents from "./Documents";
import { useChat } from "./useChat";

export default function App() {
  const [threadId, setThreadId] = useState(() => localStorage.getItem("threadId") ?? newThreadId());
  const chat = useChat(threadId);

  return (
    <div className="app">
      <Documents
        chatBusy={chat.busy}
        onSummarize={(name) => chat.ask(`Summarize the document "${name}".`)}
      />
      <Chat chat={chat} onNewChat={() => setThreadId(newThreadId())} />
    </div>
  );
}

function newThreadId(): string {
  const id = crypto.randomUUID();
  localStorage.setItem("threadId", id);
  return id;
}
