"""Turn agent runs and stored conversations into what the web interface shows."""
import json
import logging
from typing import AsyncIterator

from app.agents.agent import describe_turn

logger = logging.getLogger(__name__)


def conversation_turns(messages) -> list[dict]:
    """Group a thread's messages into question and answer pairs."""
    starts = [index for index, message in enumerate(messages) if message.type == "human"]
    turns = []
    for start, end in zip(starts, starts[1:] + [len(messages)]):
        turn = messages[start:end]
        last = turn[-1]
        # A run that was interrupted ends on a question, tool call or tool result, and has no answer.
        answer = last.text if last.type == "ai" and not last.tool_calls else None
        turns.append({"question": turn[0].text, "answer": answer, **describe_turn(turn)})
    return turns


async def stream_answer(agent, question: str, thread_id: str) -> AsyncIterator[str]:
    """
    Run the agent, yielding one JSON object per line:

    {"type": "step", "tool", "arguments"}   the agent called a tool
    {"type": "token", "text"}               next piece of the answer
    {"type": "done", "answer", "sources", "steps"}
    {"type": "error", "detail"}
    """
    config = {"configurable": {"thread_id": thread_id}}
    inputs = {"messages": [{"role": "user", "content": question}]}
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
        state = await agent.aget_state(config)
        yield event("done", **conversation_turns(state.values["messages"])[-1])
    except Exception as exc:
        logger.exception("Agent stream failed (exception_type=%s)", type(exc).__name__)
        yield event("error", detail="The agent could not finish this answer.")


def event(kind: str, **data) -> str:
    return json.dumps({"type": kind, **data}) + "\n"
