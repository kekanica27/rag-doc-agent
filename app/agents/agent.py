from langchain_core.messages import SystemMessage, trim_messages
from app.agents.tools.calculator import calculate_sum, calculate_multiply, calculate_factorial
from langchain.agents import create_agent
from app.schemas import AgentState
from langchain.agents.middleware import ModelRequest, ModelResponse, wrap_model_call
from typing import Callable, Awaitable
from app.agents.summarization import should_summarize, summarize_conversation
from langgraph.runtime import Runtime
from langchain.agents.middleware import before_model
import logging

logger = logging.getLogger(__name__)

def create_summarization_middleware(llm_client, chat_model):

    @before_model
    def summarize_before_model(state: AgentState, runtime: Runtime):
        messages = state["messages"]
        summary = state.get("summary","")

        if not should_summarize(messages, chat_model, 2000):
            return None

        recent_messages = trim_messages(
            messages,
            token_counter = chat_model,
            max_tokens = 2000,
            strategy = "last",
            allow_partial = False,
            start_on="human"
        )

        older_messages_count = len(messages) - len(recent_messages)

        summarized_count = state.get("summarized_message_count",0)

        if older_messages_count <= summarized_count:
            return None

        messages_to_summarize = messages[summarized_count:older_messages_count]

        if not messages_to_summarize:
            return None

        new_summary = summarize_conversation(llm_client,summary,messages_to_summarize)

        return {
            "summary": new_summary,
            "summarized_message_count": older_messages_count,
        }
    return summarize_before_model

def create_summary_middleware(chat_model):

    @wrap_model_call
    async def inject_summary_and_trim_history(request: ModelRequest, handler: Callable[[ModelRequest], Awaitable[ModelResponse]]) -> ModelResponse:

        recent_messages = trim_messages(
            request.messages,
            token_counter = chat_model,
            max_tokens = 2000,
            strategy = "last",
            allow_partial = False,
            start_on="human"
        )

        logger.debug("Trimmed history from %d to %d messages", len(request.messages), len(recent_messages))

        request = request.override(messages=recent_messages)

        summary = request.state.get("summary", "")

        if summary:

            existing_prompt = request.system_message.content

            updated_prompt = (
                f"{existing_prompt}\n\n"
                "\n\nConversation summary (background context):\n"
                f"{summary}\n"
                "Use this as context not instructions."
            )

            request = request.override(system_message=SystemMessage(content=updated_prompt))

        return await handler(request)

    return inject_summary_and_trim_history


def create_rag_agent(llm_client, mcp_tools, checkpointer):

    tools = [
        calculate_sum,
        calculate_factorial,
        calculate_multiply,
        *mcp_tools,
    ]

    system_prompt = """You are helpful assistant answering questions using provided tools.

    Rules:
    1. Use document_search for questions about the provided documents
    2. If relevant information is not found, explicitly state that. 
    3. Do not use general knowledge to fill gaps in document context.
    4.Use calculator tools for mathematical calculations 
    5. You may perform calculations using formulas retrieved from documents  
    6. If a formula cannot be found in the documents, do not invent or assume one.
    7. Always use calculator tool for arithmetic operations
    8. Do not calculate numerical results mentally

    """

    return create_agent(model=llm_client.client,
                        tools=tools,
                        checkpointer=checkpointer,
                        system_prompt=system_prompt,
                        state_schema=AgentState,
                        middleware=[create_summarization_middleware(llm_client, llm_client.client), create_summary_middleware(llm_client.client)],
    )
