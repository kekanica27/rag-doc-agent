from pydantic import BaseModel, Field, ConfigDict, field_validator
from typing import List, NotRequired
from langchain.agents import AgentState as BaseAgentState

class Sources(BaseModel):
    document_name: str
    page: int
    document_id: str | None = None  # missing in answers saved before ids were kept

class AskResponse(BaseModel):
    answer: str
    sources: List[Sources]

class AgentSource(BaseModel):
    document_name: str
    page: int | None = None  # None when the whole document was used
    document_id: str | None = None  # missing in answers saved before ids were kept

class AgentStep(BaseModel):
    tool: str
    arguments: dict

class AgentAskResponse(BaseModel):
    answer: str
    thread_id: str
    sources: List[AgentSource]
    steps: List[AgentStep]

class TraceEntry(BaseModel):
    """One message behind an answer, for the debug view."""
    kind: str  # "model", "tool", "summary", or "app" for a search the app added
    name: str | None = None  # the model or the tool
    text: str = ""
    tool_calls: List[AgentStep] = []
    status: str | None = None  # tools only
    seconds: float | None = None  # model calls only
    input_tokens: int | None = None
    output_tokens: int | None = None
    at: float | None = None  # seconds since the question; known only while streaming

class ThreadInfo(BaseModel):
    id: str
    title: str
    updated_at: str
    document_id: str | None  # set when the conversation is about one document

class ConversationTurn(BaseModel):
    question: str
    answer: str | None  # None when the run was interrupted
    sources: List[AgentSource]
    steps: List[AgentStep]
    trace: List[TraceEntry]

class AgentAskRequest(BaseModel):
    model_config= ConfigDict(str_strip_whitespace=True)

    question: str = Field(min_length=1)
    thread_id: str = Field(min_length=1)
    document_id: str | None = None  # limits this conversation, from now on, to one document

class DocumentRenameRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    # Names are shown to the model, so line breaks and control characters are not allowed.
    name: str = Field(min_length=1, max_length=200, pattern=r"^[^\x00-\x1f]+$")

class QuizRequest(BaseModel):
    questions: int = Field(ge=1, le=20)

class DocumentAskRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    question: str = Field(min_length=1)
    top_k: int = Field(ge=1, le=10, default=3)

class MultiDocumentSearchRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    question: str = Field(min_length=1)
    document_ids: List[str] | None = Field(default=None, min_length=1, max_length=100)
    top_k: int = Field(ge=1, le=10, default=3)

    @field_validator("document_ids")
    @classmethod
    def reject_blank_document_ids(cls, document_ids):
        if document_ids is not None and any(not document_id for document_id in document_ids):
            raise ValueError("document_ids cannot contain empty values")
        return document_ids

class DocumentSummaryResponse(BaseModel):
    document_id: str
    summary: str
    sources: List[Sources]

class AgentState(BaseAgentState):
    summary: NotRequired[str]
    summarized_message_count: NotRequired[int]
    document_id: NotRequired[str]  # the one document this conversation is about
