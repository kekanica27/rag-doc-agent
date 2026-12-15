import pytest
from asgi_lifespan import LifespanManager
from httpx import ASGITransport, AsyncClient

from app.main import app

CONFIG = {"configurable": {"thread_id": "persistent_1"}}


async def ask(question: str) -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/agent/ask", json={"question": question, "thread_id": "persistent_1"})
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_conversation_and_summary_survive_restart():
    # 1,800 words per question passes the 4,000-token limit on the third one.
    long_question = "word " * 1800

    async with LifespanManager(app):
        for _ in range(3):
            await ask(long_question)
        before = (await app.state.agent.aget_state(CONFIG)).values

    assert before["summary"] == "summary 1"
    assert before["summarized_message_count"] > 0

    async with LifespanManager(app):
        restored = (await app.state.agent.aget_state(CONFIG)).values
        assert restored["messages"] == before["messages"]
        assert restored["summary"] == before["summary"]

        await ask(long_question)
        after = (await app.state.agent.aget_state(CONFIG)).values
        summary_prompt = app.state.llm_client.prompts[0]

    assert len(after["messages"]) == len(before["messages"]) + 2
    assert after["summarized_message_count"] > before["summarized_message_count"]
    # The restored summary is carried into the next one.
    assert "summary 1" in summary_prompt
