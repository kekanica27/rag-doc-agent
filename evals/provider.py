"""promptfoo provider: asks the agent on the eval server (server.py) in a new chat for each test."""
import os
import uuid

import httpx

URL = f"http://127.0.0.1:{os.environ.get('EVAL_PORT', 8001)}"


def call_api(prompt, options, context):
    """
    Test vars: `document` names one uploaded document to chat about; leave it out to ask about all of them.
    The output is the answer. Metadata, for javascript assertions as context.providerResponse.metadata and for
    contextTransform as context.metadata:
      tools    the tool calls, a list of {tool, arguments}
      sources  the pages cited, a list of {document_name, page}
      context  what the tools returned, one text per call: the passages the answer should rest on
    """
    document = context.get("vars", {}).get("document")
    try:
        document_id = None
        if document:
            ids = {d["name"]: d["id"] for d in httpx.get(f"{URL}/documents").json()}
            if document not in ids:
                return {"error": f"{document} is not uploaded. Add it to evals/documents and restart the server."}
            document_id = ids[document]
        thread_id = f"eval-{uuid.uuid4()}"
        response = httpx.post(
            f"{URL}/agent/ask",
            json={"question": prompt, "thread_id": thread_id, "document_id": document_id},
            timeout=600,
        )
        if response.status_code == 200:
            # The answer leaves out what the tools returned; the chat's debug trace keeps it.
            trace = httpx.get(f"{URL}/agent/threads/{thread_id}").json()[-1]["trace"]
    except httpx.ConnectError:
        return {"error": f"No eval server on {URL}. Start it in evals/ with: npm run server"}
    if response.status_code != 200:
        return {"error": f"The agent failed ({response.status_code}): {response.text}"}

    body = response.json()
    context = [entry["text"] for entry in trace if entry["kind"] == "tool" and entry["text"]]
    return {
        "output": body["answer"],
        "metadata": {"tools": body["steps"], "sources": body["sources"], "context": context or ["(no tool was called)"]},
    }
