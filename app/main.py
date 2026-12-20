from fastapi import FastAPI, Request, Depends, HTTPException, UploadFile, File
from starlette.concurrency import run_in_threadpool
from starlette.responses import FileResponse, JSONResponse, RedirectResponse, StreamingResponse
from starlette.staticfiles import StaticFiles
from app.logging_config import setup_logging
from app.rag.ingestion import load_vector_store
from contextlib import asynccontextmanager
from app.services.rag_service import generate_response, GenerationError, RetrievalError
from app.schemas import AskResponse, AgentAskRequest, AgentAskResponse, ConversationTurn, DocumentSummaryResponse, DocumentAskRequest, DocumentRenameRequest, MultiDocumentSearchRequest, QuizRequest, ThreadInfo
from app.config import PROJECT_ROOT, settings
from app.rag.ollama_client import OllamaClient
from app.agents.agent import create_rag_agent, describe_turn
from app.agents.streaming import agent_input, conversation_turns, list_threads, stream_answer
from app.agents.tools.documents import create_document_tools
from app.services import document_service, quiz_service
from app.documents import (LocalUploadSource, initialize_document_db, list_documents,
    get_document, delete_document_record, ingest_source, rename_document, save_document_record)
import logging
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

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

        app.state.llm_client = OllamaClient(model=settings.ollama_model, temperature=settings.ollama_temperature, num_ctx=settings.ollama_num_ctx)
        await checkpointer.setup()
        app.state.checkpointer = checkpointer
        document_tools = create_document_tools(app.state.vector_store, app.state.document_db_path, app.state.llm_client)
        app.state.agent = create_rag_agent(app.state.llm_client, document_tools, checkpointer, app.state.document_db_path, app.state.vector_store)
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

@app.post("/documents", status_code=201)
async def upload_document(req: Request, file: UploadFile = File(...)):
    source = await req.app.state.local_upload_source.receive(file, req.app.state.uploads_directory)
    stored_path = next(req.app.state.uploads_directory.glob(f"{source.document_id}.*"), None)
    try:
        # Parsing and embedding take a while; a worker thread keeps the app responsive.
        chunks = await run_in_threadpool(ingest_source, source, req.app.state.vector_store)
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

@app.get("/documents/{document_id}/file")
def document_file(document_id: str, req: Request):
    """The original upload, shown in the browser rather than downloaded."""
    document = get_document(req.app.state.document_db_path, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    path = next(req.app.state.uploads_directory.glob(f"{document['id']}.*"), None)
    if not path:
        raise HTTPException(status_code=404, detail="Document file not found")
    # The type comes from the checked extension, never from the uploader, so a file cannot run as a web page.
    return FileResponse(
        path,
        media_type="application/pdf" if path.suffix == ".pdf" else "text/plain",
        filename=document["name"],
        content_disposition_type="inline",
        headers={"X-Content-Type-Options": "nosniff"},
    )

@app.patch("/documents/{document_id}")
def update_document(document_id: str, request: DocumentRenameRequest, req: Request):
    document = get_document(req.app.state.document_db_path, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    return rename_document(req.app.state.document_db_path, req.app.state.vector_store, document, request.name)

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
    # The user chose this document, so its closest passages are always used: no cut-off.
    return generate_response(request.question, req.app.state.vector_store, llm_client,
        top_k=request.top_k, filters={"document_id": document_id}, cut_off=False)

@app.post("/documents/{document_id}/summary", response_model=DocumentSummaryResponse)
def summarize_document(document_id: str, req: Request, llm_client=Depends(get_llm_client)):
    document = get_document(req.app.state.document_db_path, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    try:
        result = document_service.summarize_document(document, req.app.state.vector_store, req.app.state.document_db_path, llm_client)
    except Exception as exc:
        logger.exception("Document summary generation failed")
        raise HTTPException(status_code=502, detail="Failed to generate document summary") from exc
    if result is None:
        raise HTTPException(status_code=422, detail="Document has no extractable text")
    sources = [{"document_name": document["name"], "page": page, "document_id": document_id} for page in result["pages"]]
    return {"document_id": document_id, "summary": result["summary"], "sources": sources}

@app.get("/documents/{document_id}/quiz")
def quiz_size(document_id: str, req: Request):
    """How many questions suit the document's length, and the most that can be asked for."""
    document = get_document(req.app.state.document_db_path, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    size = quiz_service.quiz_size(req.app.state.vector_store, document)
    if size is None:
        raise HTTPException(status_code=422, detail="Document has no extractable text")
    return {"suggested_questions": size[0], "max_questions": size[1]}

@app.post("/documents/{document_id}/quiz")
def create_quiz(document_id: str, request: QuizRequest, req: Request, llm_client=Depends(get_llm_client)):
    """New multiple-choice questions about the document, from passages across it."""
    document = get_document(req.app.state.document_db_path, document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    try:
        questions = quiz_service.generate_quiz(document, req.app.state.vector_store, llm_client, request.questions)
    except Exception as exc:
        logger.exception("Quiz generation failed")
        raise HTTPException(status_code=502, detail="Failed to write quiz questions") from exc
    if questions is None:
        raise HTTPException(status_code=422, detail="Document has no extractable text")
    if not questions:
        raise HTTPException(status_code=502, detail="The model wrote no usable questions. Try again.")
    return {"document_id": document_id, "questions": questions}

def check_document(request: AgentAskRequest, req: Request):
    if request.document_id and not get_document(req.app.state.document_db_path, request.document_id):
        raise HTTPException(status_code=404, detail="Document not found")

@app.post("/agent/ask", response_model=AgentAskResponse, dependencies=[Depends(check_document)])
async def agent_ask(request: AgentAskRequest, req: Request):

    try:
        response = await req.app.state.agent.ainvoke(
            agent_input(request.question, request.document_id),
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
        "thread_id": request.thread_id,
        **describe_turn(response["messages"]),
    }

@app.post("/agent/stream", dependencies=[Depends(check_document)])
def agent_stream(request: AgentAskRequest, req: Request):
    return StreamingResponse(
        stream_answer(req.app.state.agent, request.question, request.thread_id, request.document_id),
        media_type="application/x-ndjson",
    )

@app.get("/agent/threads", response_model=list[ThreadInfo])
async def agent_threads(req: Request):
    return await list_threads(req.app.state.checkpointer)

@app.delete("/agent/threads/{thread_id}", status_code=204)
async def remove_thread(thread_id: str, req: Request):
    await req.app.state.checkpointer.adelete_thread(thread_id)

@app.get("/agent/threads/{thread_id}", response_model=list[ConversationTurn])
async def agent_thread(thread_id: str, req: Request):
    state = await req.app.state.agent.aget_state({"configurable": {"thread_id": thread_id}})
    return conversation_turns(state.values.get("messages", []))


# Registered last so it never hides an API route.
FRONTEND_BUILD = PROJECT_ROOT / "frontend" / "dist"
if FRONTEND_BUILD.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_BUILD, html=True))
else:
    @app.get("/", include_in_schema=False)
    def read_root():
        return RedirectResponse("/docs")
