"""Turn agent runs and stored conversations into what the web interface shows."""
import json
import logging
import time
from typing import AsyncIterator

from app.agents.agent import describe_turn
from app.schemas import TraceEntry

logger = logging.getLogger(__name__)


def trace_entry(message) -> TraceEntry:
    """Describe a model or tool message for the debug view."""
    if message.type == "tool":
        return TraceEntry(kind="tool", name=message.name, text=message.text, status=message.status)
    usage = message.usage_metadata or {}
    duration = message.response_metadata.get("total_duration")  # Ollama reports nanoseconds
    return TraceEntry(
        kind="app" if message.response_metadata.get("added_by_app") else "model",
        name=message.response_metadata.get("model"),
        text=message.text,
        tool_calls=[{"tool": call["name"], "arguments": call["args"]} for call in message.tool_calls],
        seconds=duration / 1e9 if duration else None,
        input_tokens=usage.get("input_tokens"),
        output_tokens=usage.get("output_tokens"),
    )


async def list_threads(checkpointer) -> list[dict]:
    """List stored conversations, the most recently used first."""
    async with checkpointer.lock, checkpointer.conn.execute(
        "SELECT thread_id FROM checkpoints WHERE checkpoint_ns = '' GROUP BY thread_id ORDER BY MAX(checkpoint_id) DESC"
    ) as cursor:
        thread_ids = [row[0] for row in await cursor.fetchall()]
    threads = []
    for thread_id in thread_ids:
        saved = await checkpointer.aget_tuple({"configurable": {"thread_id": thread_id}})
        if saved is None:  # deleted in the meantime
            continue
        messages = saved.checkpoint["channel_values"].get("messages", [])
        title = next((message.text for message in messages if message.type == "human"), "")
        threads.append({"id": thread_id, "title": title[:100] or "Untitled chat", "updated_at": saved.checkpoint["ts"],
                        "document_id": saved.checkpoint["channel_values"].get("document_id")})
    return threads


def conversation_turns(messages) -> list[dict]:
    """Group a thread's messages into question and answer pairs."""
    starts = [index for index, message in enumerate(messages) if message.type == "human"]
    turns = []
    for start, end in zip(starts, starts[1:] + [len(messages)]):
        turn = messages[start:end]
        last = turn[-1]
        # A run that was interrupted ends on a question, tool call or tool result, and has no answer.
        answer = last.text if last.type == "ai" and not last.tool_calls else None
        trace = [trace_entry(message).model_dump() for message in turn if message.type in ("ai", "tool")]
        turns.append({"question": turn[0].text, "answer": answer, **describe_turn(turn), "trace": trace})
    return turns


def agent_input(question: str, document_id: str | None) -> dict:
    """What one question adds to the conversation. A document, once given, stays with the thread."""
    inputs: dict = {"messages": [{"role": "user", "content": question}]}
    if document_id:
        inputs["document_id"] = document_id
    return inputs


async def stream_answer(agent, question: str, thread_id: str, document_id: str | None = None) -> AsyncIterator[str]:
    """
    Run the agent, yielding one JSON object per line:

    {"type": "step", "tool", "arguments"}   the agent called a tool
    {"type": "token", "text"}               next piece of the answer
    {"type": "trace", "kind", ...}          a finished model call, tool result or history summary (see TraceEntry)
    {"type": "done", "answer", "sources", "steps"}
    {"type": "error", "detail"}
    """
    config = {"configurable": {"thread_id": thread_id}}
    inputs = agent_input(question, document_id)
    started = time.monotonic()

    def trace(entry: TraceEntry) -> str:
        entry.at = round(time.monotonic() - started, 2)
        return event("trace", **entry.model_dump())

    try:
        async for mode, data in agent.astream(inputs, config, stream_mode=["messages", "updates"]):
            if mode == "messages":
                message, metadata = data
                # Summaries written by tools or middleware come from other nodes and are not the answer.
                if metadata.get("langgraph_node") == "model" and message.text:
                    yield event("token", text=message.text)
            else:
                for message in (data.get("model") or {}).get("messages", []):
                    for call in message.tool_calls:
                        yield event("step", tool=call["name"], arguments=call["args"])
                for update in data.values():
                    if not isinstance(update, dict):
                        continue
                    if update.get("summary"):
                        yield trace(TraceEntry(kind="summary", text=update["summary"]))
                    for message in update.get("messages", []):
                        if message.type in ("ai", "tool"):
                            yield trace(trace_entry(message))
        state = await agent.aget_state(config)
        turn = conversation_turns(state.values["messages"])[-1]
        del turn["trace"]  # already sent, entry by entry
        yield event("done", **turn)
    except Exception as exc:
        logger.exception("Agent stream failed (exception_type=%s)", type(exc).__name__)
        yield event("error", detail="The agent could not finish this answer.")


def event(event_type: str, /, **data) -> str:
    return json.dumps({"type": event_type, **data}) + "\n"
