from fastapi import FastAPI, Request, Depends, HTTPException, UploadFile, File
from langchain_mcp_adapters.client import MultiServerMCPClient
from starlette.responses import JSONResponse
from app.logging_config import setup_logging
from app.rag.ingestion import load_vector_store
from contextlib import asynccontextmanager
from app.services.rag_service import generate_response, GenerationError, RetrievalError
from app.schemas import AskResponse, AgentAskRequest, DocumentAskRequest, MultiDocumentSearchRequest
from app.config import settings
from app.rag.ollama_client import OllamaClient
from app.agents.agent import create_rag_agent
from app.documents import (LocalUploadSource, initialize_document_db, list_documents,
    get_document, delete_document_record, ingest_source, save_document_record, document_chunks)
from app.rag.generation import generate_answer
import logging
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
import sys

setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with AsyncSqliteSaver.from_conn_string(str(settings.checkpoint_db_path)) as checkpointer:
        app.state.vector_store = load_vector_store()
        initialize_document_db(settings.document_db_path)
        app.state.document_db_path = settings.document_db_path
        app.state.uploads_directory = settings.uploads_directory
        app.state.local_upload_source = LocalUploadSource()

        mcp_client = MultiServerMCPClient(
            {
                "python_docs": {
                    "command": sys.executable,
                    "args": ["-m", "app.mcp_server.server"],
                    "transport": "stdio"
                }
            }
        )

        try:
            mcp_tools = await mcp_client.get_tools()
        except Exception:
            logger.exception("Failed to load tools from MCP server python_docs during startup")
            raise

        logger.info("Loaded %d tools from MCP server python_docs: %s", len(mcp_tools), [tool.name for tool in mcp_tools])
        app.state.llm_client = OllamaClient(model=settings.ollama_model,temperature=settings.ollama_temperature)
        await checkpointer.setup()
        app.state.agent = create_rag_agent(llm_client=app.state.llm_client, mcp_tools=mcp_tools, checkpointer=checkpointer)
        yield


app = FastAPI(lifespan=lifespan)

def get_llm_client(request: Request):
    return request.app.state.llm_client

@app.exception_handler(RetrievalError)
async def retrieval_exception_handler(request: Request, exc: RetrievalError):
    return JSONResponse(status_code=503, content={'detail': 'Document retrieval service is unavailable'})

@app.exception_handler(GenerationError)
async def generation_exception_handler(request: Request, exc: GenerationError):
    return JSONResponse(status_code=502, content={'detail': 'Failed to generate answer'})

@app.get("/")
def read_root():
    return {"message": "Hello"}

@app.post("/documents", status_code=201)
async def upload_document(req: Request, file: UploadFile = File(...)):
    source = await req.app.state.local_upload_source.receive(file, req.app.state.uploads_directory)
    stored_path = next(req.app.state.uploads_directory.glob(f"{source.document_id}.*"), None)
    try:
        chunks = ingest_source(source, req.app.state.vector_store)
        save_document_record(req.app.state.document_db_path, source)
    except HTTPException:
        if stored_path:
            stored_path.unlink(missing_ok=True)
        raise
    except Exception as exc:
        if stored_path:
            stored_path.unlink(missing_ok=True)
        try:
            req.app.state.vector_store.delete(where={"document_id": source.document_id})
        except Exception:
            logger.exception("Could not roll back vector chunks for %s", source.document_id)
        logger.exception("Document ingestion failed")
        raise HTTPException(status_code=500, detail="Document ingestion failed") from exc
    return {"id": source.document_id, "name": source.name, "source_type": source.source_type, "chunks": chunks}

@app.get("/documents")
def documents(req: Request):
    return list_documents(req.app.state.document_db_path)

@app.post("/documents/search", response_model=AskResponse)
def search_documents(request: MultiDocumentSearchRequest, req: Request, llm_client=Depends(get_llm_client)):
    available_documents = list_documents(req.app.state.document_db_path)
    available_ids = {document["id"] for document in available_documents}

    if request.document_ids is None:
        document_ids = [document["id"] for document in available_documents]
    else:
        document_ids = list(dict.fromkeys(request.document_ids))
        unknown_ids = [document_id for document_id in document_ids if document_id not in available_ids]
        if unknown_ids:
            raise HTTPException(status_code=404, detail={"message": "Document not found", "document_ids": unknown_ids})

    if not document_ids:
        return {"answer": "I don't have enough information to answer.", "sources": []}

    return generate_response(
        request.question,
        req.app.state.vector_store,
        llm_client,
        top_k=request.top_k,
        filters={"document_id": {"$in": document_ids}},
    )

@app.get("/documents/{document_id}")
def document_detail(document_id: str, req: Request):
    document = get_document(req.app.state.document_db_path, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    return document

@app.delete("/documents/{document_id}", status_code=204)
def remove_document(document_id: str, req: Request):
    document = get_document(req.app.state.document_db_path, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    req.app.state.vector_store.delete(where={"document_id": document_id})
    for path in req.app.state.uploads_directory.glob(f"{document_id}.*"):
        path.unlink(missing_ok=True)
    delete_document_record(req.app.state.document_db_path, document_id)

@app.post("/documents/{document_id}/ask", response_model=AskResponse)
def ask_document(document_id: str, request: DocumentAskRequest, req: Request, llm_client=Depends(get_llm_client)):
    document = get_document(req.app.state.document_db_path, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    return generate_response(request.question, req.app.state.vector_store, llm_client,
        top_k=request.top_k, filters={"document_id": document_id})

@app.post("/documents/{document_id}/summary")
def summarize_document(document_id: str, req: Request, llm_client=Depends(get_llm_client)):
    document = get_document(req.app.state.document_db_path, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    chunks = document_chunks(req.app.state.vector_store, document_id)
    if not chunks:
        raise HTTPException(status_code=422, detail="Document has no extractable text")
    context = "\n\n".join(item["text"] for item in chunks)
    try:
        summary = generate_answer("Summarize the document's main ideas, key facts, and conclusions.", context, llm_client)
    except Exception as exc:
        logger.exception("Document summary generation failed")
        raise HTTPException(status_code=502, detail="Failed to generate document summary") from exc
    sources = [{"document_name": document["name"], "page": page} for page in sorted({item["metadata"].get("page", 1) for item in chunks})]
    return {"document_id": document_id, "summary": summary, "sources": sources}

@app.post("/agent/ask")
async def agent_ask(request: AgentAskRequest, req: Request):

    try:
        response = await req.app.state.agent.ainvoke(
            {
                "messages": [
                    {"role": "user", "content": request.question},
                ]
            },
            config = {
                "configurable": {
                    "thread_id": request.thread_id
                }
            }
        )
    except Exception as exc:
        logger.exception("Agent execution failed (exception_type=%s)", type(exc).__name__)
        raise HTTPException(status_code=502, detail="Agent execution failed")


    return {
        "answer": response["messages"][-1].content,
        "thread_id": request.thread_id
    }
