from unittest.mock import Mock
from langchain_core.messages import HumanMessage, AIMessage
from app.agents.summarization import summarize_conversation

def test_summarize_conversation():
    llm_client = Mock()
    llm_client.invoke.return_value = "User is learning Python and prefers list examples."

    existing_summary = "User is learning Python."

    messages = [
        HumanMessage(content="Show me Python list examples."),
        AIMessage(content="Here are some list examples."),
    ]

    result = summarize_conversation(llm_client, "", messages)
    assert result == "User is learning Python and prefers list examples."

    llm_client.invoke.assert_called_once()
    prompt = llm_client.invoke.call_args.args[0]

    assert isinstance(prompt, str)
    assert "Show me Python list examples." in prompt
    assert "Here are some list examples." in prompt