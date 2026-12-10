import uuid
from pydantic import BaseModel, Field

class UploadResponse(BaseModel):
    message: str
    document_id: str
    filename: str
    file_size: int
    status: str


class PDFExtractionResponse(BaseModel):
    document_id: str
    filename: str
    total_pages: int
    extracted_pages: int
    pages: list[dict]


class ChunkingResponse(BaseModel):
    document_id: str
    filename: str
    total_chunks: int
    chunk_size: int
    chunk_overlap: int
    chunks: list[dict]


class SearchRequest(BaseModel):
    query: str
    top_k: int = 3


class SearchResult(BaseModel):
    document_id: str
    content: str
    source: str
    page_number: int
    chunk_id: str
    score: float


class SearchResponse(BaseModel):
    query: str
    total_results: int
    results: list[SearchResult]




class SearchRequest(BaseModel):
    query: str = Field(min_length=1)
    top_k: int = Field(default=3, ge=1, le=20)


class SearchResult(BaseModel):
    id: str
    document_id: str
    content: str
    source: str
    page_number: int
    chunk_id: str
    score: float | None = None


class SearchResponse(BaseModel):
    query: str
    total_results: int
    results: list[SearchResult]

class ChatRequest(BaseModel):
    question: str = Field(min_length=1)
    top_k: int = Field(default=3, ge=1, le=20)
    document_id: str | None = None


class ChatSource(BaseModel):
    document_id: str
    source: str
    page_number: int
    chunk_id: str
    score: float | None = None


class ChatResponse(BaseModel):
    question: str
    answer: str
    total_sources: int
    sources: list[ChatSource]

class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)

    conversation_id: uuid.UUID | None = None

    top_k: int = Field(default=5, ge=1, le=20)

    document_id: str | None = None