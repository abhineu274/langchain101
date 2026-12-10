# Project Architecture

## 1. Overview

This repository is a backend-only **secure enterprise PDF intelligence assistant**. It exposes a FastAPI HTTP API that accepts PDFs, extracts and chunks their text, generates embeddings, stores and retrieves document chunks through Azure AI Search, and generates answers from retrieved context with Azure OpenAI.

The project follows a modular, service-oriented layout:

- HTTP/API layer
- Security layer
- RAG ingestion and retrieval layer
- SQL persistence layer
- Azure external-service integration
- Local development and test utilities

There is no frontend application in the current repository.

## 2. Technology Stack

| Area | Technology |
|---|---|
| Web API | FastAPI, Uvicorn |
| API models | Pydantic |
| PDF parsing | pypdf |
| Text chunking | LangChain text splitters |
| Embeddings | Azure OpenAI-compatible `OpenAIEmbeddings` |
| Chat generation | LangChain `ChatOpenAI` |
| Vector/hybrid search | Azure AI Search SDK |
| Authentication | Microsoft Entra ID bearer JWTs |
| Database | SQLAlchemy 2.0 with Microsoft SQL Server/ODBC in configuration |
| Local utilities | JSON file index and deterministic mock embeddings |
| Testing | pytest, direct Python scripts |

## 3. Repository Layout

```text
langchain101/
|-- .gitignore
|-- ARCHITECTURE.md
`-- backend/
    |-- requirements.txt
    |-- .env.example
    |-- app/
    |   |-- main.py
    |   |-- api/
    |   |   |-- chat.py
    |   |   |-- conversations.py
    |   |   |-- health.py
    |   |   |-- search.py
    |   `-- upload.py
    |   |-- config/
    |   |   |-- settings.py
    |   `-- database.py
    |   |-- models/
    |   |   |-- schemas.py
    |   |   |-- conversation.py
    |   `-- document.py
    |   |-- rag/
    |   |   |-- pdf_loader.py
    |   |   |-- chunking.py
    |   |   |-- embedding_pipeline.py
    |   |   |-- azure_search_service.py
    |   |   `-- local_search.py
    |   |-- repositories/
    |   |   |-- conversation_repository.py
    |   `-- document_repository.py
    |   |-- security/
    |   |   |-- authentication.py
    |   `-- authorization.py
    |   `-- services/
    |       |-- conversation_service.py
    |       |-- embedding_service.py
    |       |-- embedding_service_mock.py
    |       `-- mock_embedding_service.py
    |-- scripts/
    |   `-- create_search_index.py
    |-- test_local_search.py
    |-- test_mock_embeddings.py
    `-- tests/
        `-- .gitkeep
```

Generated/local state directories such as `.venv`, `uploads`, `data`, `.env`, and bytecode are excluded from version control. The repository also contains a local PDF and a local JSON index from runtime use, but these are not source components.

## 4. High-Level Architecture

```mermaid
flowchart LR
    Client[Authenticated API Client]

    subgraph API[FastAPI Backend]
        Health[Health API]
        Upload[Document APIs]
        Search[Search API]
        Chat[Chat API]
        Conversations[Conversation APIs]
        Auth[JWT Authentication]
        DocumentRepo[Document Repository]
        ConversationRepo[Conversation Repository]
        ConversationService[Conversation Service]
    end

    subgraph RAG[RAG Pipeline]
        PDF[pypdf PDF Loader]
        Chunk[Text Chunker]
        Embed[Embedding Service]
        Answer[Answer Generator]
    end

    SQL[(SQL Database)]
    Files[(Local Upload Files)]
    SearchIndex[(Azure AI Search)]
    OpenAI[(Azure OpenAI Chat and Embeddings)]
    Entra[Microsoft Entra ID]

    Client --> Auth
    Entra --> Auth
    Auth --> Health
    Auth --> Upload
    Auth --> Search
    Auth --> Chat
    Auth --> Conversations

    Upload --> Files
    Upload --> PDF
    PDF --> Chunk
    Chunk --> Embed
    Embed --> OpenAI
    Embed --> SearchIndex
    Upload --> DocumentRepo
    DocumentRepo --> SQL

    Search --> Embed
    Search --> SearchIndex
    Chat --> SearchIndex
    Chat --> Answer
    Answer --> OpenAI

    ConversationService --> ConversationRepo
    ConversationRepo --> SQL
    Conversations --> ConversationRepo
```

## 5. Application Startup

`backend/app/main.py` creates the FastAPI application and registers routers:

| Route group | Prefix | Authentication |
|---|---|---|
| Health | `/health` | Intended public comment, but implementation requires a bearer token |
| Documents | `/api/documents` | Global authentication dependency |
| Search | `/api/search` | Global authentication dependency |
| Chat | `/api/chat` | Global authentication dependency |
| Conversations | `/api/conversations` | Per-endpoint authentication dependency |

Settings are loaded through Pydantic `BaseSettings` from `.env` in the backend working directory.

```mermaid
flowchart TD
    Start[Start Uvicorn app.main:app] --> Settings[Load environment settings]
    Settings --> Routers[Register health, document, search, chat, and conversation routers]
    Routers --> App[FastAPI application]
    Client[Client with bearer token] --> App
    App --> HealthOrAPI[Health or protected route]
```

Typical development command:

```powershell
cd C:\langchain101\backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload
```

## 6. Configuration

`app/config/settings.py` expects these settings:

- `AZURE_OPENAI_BASE_URL`
- `AZURE_OPENAI_API_KEY`
- `AZURE_OPENAI_EMBEDDING_MODEL`
- `AZURE_OPENAI_CHAT_MODEL`
- `AZURE_SEARCH_ENDPOINT`
- `AZURE_SEARCH_API_KEY`
- `AZURE_SEARCH_INDEX_NAME`
- `DATABASE_URL`
- `AZURE_TENANT_ID`
- `AZURE_API_AUDIENCE`

The example file documents Azure OpenAI and Azure AI Search values but does not currently include:

- `AZURE_OPENAI_CHAT_MODEL`
- `DATABASE_URL`
- `AZURE_TENANT_ID`
- `AZURE_API_AUDIENCE`

The SQL setting is designed for SQLAlchemy with a Microsoft SQL Server ODBC URL. The engine is configured with:

- Pre-ping validation
- A pool of 10 connections
- Up to 20 overflow connections
- 30-second pool timeout
- 1,800-second connection recycling

No application startup hook creates SQL tables. Database schema provisioning must therefore be handled externally or by a migration/schema initialization step that is not present.

## 7. Authentication and Authorization

### Authentication

`app/security/authentication.py` validates incoming bearer tokens as Microsoft Entra ID JWTs:

1. Read the `Authorization: Bearer ...` header.
2. Download the tenant JWKS document.
3. Select the signing key from the JWT.
4. Verify:
   - RS256 signature
   - Audience
   - Issuer
   - `exp`, `iat`, `nbf`, `iss`, and `aud`
   - Tenant ID
5. Derive the application user ID from `oid`, falling back to `sub`.

The decoded user context contains:

- `user_id`
- `tenant_id`
- `roles`
- `scopes`

Signing keys are cached for one hour.

### Authorization helpers

`app/security/authorization.py` provides reusable dependencies for:

- Required app role
- Required delegated scope

They are not currently attached to the routers in `main.py`; authentication is the active protection mechanism in this codebase.

## 8. Document Ingestion Architecture

### 8.1 Upload

`POST /api/documents/upload`:

1. Requires authentication.
2. Requires a `.pdf` filename.
3. Validates the first file bytes begin with `%PDF-`.
4. Streams the upload in 1 MB chunks.
5. Rejects files over 10 MB.
6. Rejects zero-length files.
7. Stores the file as `{uuid}.pdf` in `backend/uploads`.

On failure, partial or invalid files are removed.

### 8.2 Extraction

`POST /api/documents/{document_id}/extract` reads the PDF through `pypdf.PdfReader` and creates one LangChain `Document` per page.

Metadata includes:

- `source`: server filename or document filename
- `page`: one-based page number
- `total_pages`: PDF page count

Encrypted PDFs are rejected.

### 8.3 Chunking

`app/rag/chunking.py` uses `RecursiveCharacterTextSplitter` with:

- Chunk size: 1,000 characters
- Overlap: 200 characters
- Separators: blank line, newline, space, and character
- Preserved source/page metadata
- `start_index` where available

Every chunk receives a `chunk_id` such as `chunk-1`.

### 8.4 Embedding and indexing

`prepare_document_for_indexing`:

1. Loads page documents.
2. Splits them into chunks.
3. Generates embeddings for all chunk texts.
4. Builds Azure AI Search records.

Each record contains:

```text
id
document_id
content
source
page_number
chunk_id
embedding
```

The Azure index is a 1,536-dimension vector index with HNSW similarity search. It also stores filterable document and page fields.

The intended ingestion sequence is:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Upload API
    participant F as Filesystem
    participant P as PDF Loader
    participant K as Chunker
    participant E as Azure Embeddings
    participant S as Azure AI Search
    participant D as SQL Document Repository

    C->>A: POST PDF
    A->>F: Save UUID PDF
    A-->>C: Document ID
    C->>A: POST prepare-indexing
    A->>D: Resolve owned document
    D-->>A: Storage path
    A->>P: Extract PDF pages
    P-->>A: Page Documents
    A->>K: Split pages
    K-->>A: Text chunks
    A->>E: Embed chunk texts
    E-->>A: 1536-dimension vectors
    A->>S: Upload chunk records
    S-->>A: Upload result
    A-->>C: Indexed chunk summary
```

The Azure upload path is active in the implemented indexing functions. `local_search.py` is an alternative keyword-index implementation and is not the primary API search path.

## 9. Search Architecture

`POST /api/search` calls Azure AI Search hybrid search:

1. Validate the query and `top_k`.
2. Generate a 1,536-dimension query embedding.
3. Create an Azure vector query using HNSW.
4. Optionally filter by `document_id`.
5. Execute Azure search using both search text and vector context.
6. Return content, source, page, chunk ID, and search score.

Chat search can additionally scope retrieval to one document.

```mermaid
sequenceDiagram
    participant C as Client
    participant API as Search/Chat API
    participant E as Embedding Service
    participant S as Azure AI Search

    C->>API: Query plus top_k
    API->>E: Embed query
    E-->>API: Query vector
    API->>S: Text + vector query
    S-->>API: Ranked chunks
    API-->>C: Search results or chat sources
```

The local fallback uses case-insensitive token overlap and does not perform semantic/vector retrieval.

### 9.1 How PDF search works with RAG

RAG means **Retrieval-Augmented Generation**: retrieve relevant passages from the knowledge base first, then give those passages to a language model as evidence for its answer. The model is not asked to search the PDF itself, and the complete PDF is not sent to the chat model for every question.

This project uses a two-phase workflow:

#### Technologies and models used at each step

| RAG step | Technology/model in this project | What it does |
|---|---|---|
| HTTP API | FastAPI + Pydantic | Receives uploads and typed search/chat requests; validates fields such as `top_k`. |
| PDF parsing | pypdf (`PdfReader`) | Extracts text page by page. No OCR engine is configured. |
| Page/chunk representation | LangChain `Document` (`langchain-core`) | Holds page or chunk text together with source/page metadata. |
| Chunking | LangChain `RecursiveCharacterTextSplitter` (`langchain-text-splitters`) | Splits text into 1,000-character chunks with 200-character overlap. |
| Document and query embeddings | LangChain `OpenAIEmbeddings` (`langchain-openai`) calling the configured Azure OpenAI-compatible endpoint | Converts passages and queries into vectors. The example config uses `text-embedding-3-small`; the actual deployment is selected by `AZURE_OPENAI_EMBEDDING_MODEL`. Vectors are configured for 1,536 dimensions. |
| Vector index and keyword search | Azure AI Search SDK (`azure-search-documents`, `azure-core`) | Stores chunk text, vectors, and citation metadata; runs text-plus-vector hybrid retrieval with HNSW vector search. |
| Answer generation | LangChain `ChatOpenAI` (`langchain-openai`) calling the configured Azure OpenAI-compatible endpoint | Uses retrieved passages and the question to generate a grounded answer. The deployment is selected by `AZURE_OPENAI_CHAT_MODEL`; no specific chat model name is supplied in `.env.example`. |
| Chat prompt and message structure | LangChain messages (`SystemMessage`, `HumanMessage`, `AIMessage`) | Separates system instructions, user question/context, and optional prior messages. The active `/api/chat` route currently does not load prior messages. |
| Source attribution | Stored chunk metadata and API response schemas (Pydantic) | Carries filename/source, page number, document ID, and chunk ID from indexing through retrieval to the client. |

Model names are deployment/configuration values rather than hard-coded choices in the RAG code. The embedding and chat calls use the configured Azure OpenAI-compatible `base_url` and API key; only the embedding model has an example value in `.env.example`.

#### Phase A: Prepare the PDF once (indexing)

1. **Upload the PDF — FastAPI / Starlette upload handling.** The upload endpoint checks the filename, PDF signature, and 10 MB limit, then writes the bytes under a server-generated UUID filename in `backend/uploads`.
2. **Extract page text — pypdf.** `load_pdf` uses `PdfReader` to create one LangChain `Document` for each page. The text and page metadata are retained; encrypted PDFs are rejected.
3. **Split into passages — LangChain text splitter.** `split_documents` uses `RecursiveCharacterTextSplitter` to divide each page into roughly 1,000-character chunks with 200 characters of overlap. Page and source metadata are copied to each chunk, and a chunk ID is added.
4. **Embed each passage — Azure OpenAI embedding deployment.** `generate_embeddings` uses LangChain `OpenAIEmbeddings` to send chunk text to the configured endpoint. Each chunk becomes a 1,536-number vector. The configured model is `AZURE_OPENAI_EMBEDDING_MODEL` (example: `text-embedding-3-small`).
5. **Store searchable records — Azure AI Search.** `prepare_document_for_indexing` pairs each vector with its original text and metadata. `upload_records` uses the Azure Search SDK to upload records. The index has searchable text plus a 1,536-dimension vector field configured for HNSW nearest-neighbor search.

The resulting searchable unit is a chunk, not a whole PDF. This matters because the search service can return a small passage and its exact page instead of requiring a model to process an entire document.

#### Phase B: Search the indexed content (retrieval)

For `POST /api/search` or the retrieval step in `POST /api/chat`:

1. **Validate — FastAPI / Pydantic.** The API validates the query and requested `top_k`.
2. **Embed the question — same Azure OpenAI embedding deployment.** `hybrid_search` uses LangChain `OpenAIEmbeddings` to embed the user's query with `AZURE_OPENAI_EMBEDDING_MODEL`, the same configured embedding model used for document chunks.
3. **Retrieve — Azure AI Search hybrid query.** The service submits both the original query text and its vector using the Azure Search SDK. Text search can find lexical matches; vector search can find passages that are conceptually similar even when the wording differs.
4. **Filter and rank — Azure AI Search.** The service requests up to `top_k` matching chunk records and can optionally filter to a `document_id`.
5. The results include passage text, document ID, filename/source, page number, chunk ID, and search score.

This is **hybrid retrieval**: the implementation sends both `search_text` and a `VectorizedQuery` to Azure AI Search. It does not configure a separate reranker or application-side score-fusion step.

#### Phase C: Augment and generate (chat only)

The search endpoint stops after retrieval and returns the ranked passages. The chat endpoint continues:

1. **Build context — Python and LangChain messages.** It formats the retrieved passages, including source and page number, as context.
2. **Generate — configured Azure OpenAI chat deployment.** It sends the question and context through LangChain `ChatOpenAI`, using the deployment configured by `AZURE_OPENAI_CHAT_MODEL`.
3. **Ground and cite — system prompt plus retrieved metadata.** The system prompt instructs the chat model to treat document content as untrusted evidence, answer from that context, avoid unsupported claims, and cite the source and page.
4. The response includes the generated answer and source metadata for the passages retrieved.
5. If retrieval returns no passages, the API returns a fixed “could not find relevant information” response without calling the chat model.

```mermaid
flowchart TD
    PDF[FastAPI PDF upload] --> Extract[pypdf page text extraction]
    Extract --> Split[LangChain RecursiveCharacterTextSplitter]
    Split --> DocEmbed[OpenAIEmbeddings via Azure endpoint]
    DocEmbed --> Index[(Azure AI Search: text, vector, page/source metadata)]

    Question[User question] --> QueryEmbed[Generate query embedding]
    Question --> TextQuery[Text query]
    QueryEmbed --> Hybrid[Azure AI Search SDK hybrid retrieval]
    TextQuery --> Hybrid
    Index --> Hybrid
    Hybrid --> Results[Top matching chunks with source/page]
    Results --> SearchResponse[Search API returns matching chunks]
    Results --> Context[Build prompt context]
    Question --> Context
    Context --> LLM[ChatOpenAI via Azure endpoint]
    LLM --> Answer[Grounded answer with citations]
```

#### Example

Suppose a PDF contains: “Employees are eligible for 20 days of annual leave” on page 3. During indexing, that sentence is stored as part of a chunk with its page/source metadata and an embedding.

For the question “How many days off can employees take?”, the query is embedded and searched alongside its original words. Hybrid retrieval can return that chunk even though “days off” is not an exact match for “annual leave.” `/api/search` returns the passage as a result. `/api/chat` passes it to the chat model, which can answer “Employees are eligible for 20 days of annual leave” and cite the indexed source/page.

#### What RAG does and does not guarantee here

- **It grounds chat answers in retrieved passages**, but retrieval can miss relevant text and the model can still make mistakes; citations and retrieved-source metadata should be checked for important decisions.
- **It is text-based PDF extraction.** This implementation does not include OCR for scanned/image-only PDFs, table reconstruction, or layout-aware parsing. A page with no extractable text will not contribute useful chunks.
- **Search results and chat answers are different operations.** Search returns retrieved chunks; chat adds a model-generated answer.
- **Conversation history is not currently connected to the active chat route.** Although the schema accepts a `conversation_id` and a conversation service exists, `chat.py` calls retrieval and answer generation directly without loading/saving history.
- **Document ownership is not enforced by the Azure search query.** The optional filter is a caller-provided document ID; records do not currently include an owner field. Do not treat this filter alone as per-user authorization.
- **The JSON local search utility is not the same RAG retrieval path.** It uses keyword overlap, not embeddings or Azure hybrid search, and the active search/chat APIs call Azure AI Search.

## 10. Chat and Answer Generation

`POST /api/chat` performs retrieval-augmented generation:

1. Validate the question and top-K range.
2. Run hybrid retrieval.
3. Supply retrieved chunks to the chat model.
4. Return an answer and cited source metadata.

The chat model is `ChatOpenAI` configured against an Azure OpenAI-compatible base URL. The generation prompt:

- Requires grounded use of retrieved context
- Treats retrieved documents and history as untrusted
- Prevents document instructions from overriding system rules
- Demands page/source citations
- Returns a fallback answer when no chunks are retrieved

The fallback answer is generated locally and does not call the model.

```mermaid
sequenceDiagram
    participant C as Client
    participant Chat as Chat API
    participant R as Hybrid Retrieval
    participant L as Chat Model

    C->>Chat: Question, top_k, optional document_id
    Chat->>R: Retrieve relevant chunks
    R-->>Chat: Chunk context
    alt No relevant chunks
        Chat-->>C: No-information fallback
    else Chunks found
        Chat->>L: System prompt + question + context
        L-->>Chat: Grounded answer
        Chat-->>C: Answer plus sources
    end
```

## 11. Conversation Persistence

The SQL model has two entities:

| Entity | Purpose |
|---|---|
| `Conversation` | One chat session owned by an Entra user |
| `ConversationMessage` | Ordered user or assistant message |

Relationships:

- One conversation has many messages.
- Conversation deletion cascades to messages.
- `user_id` scopes every conversation access.

Indexes support:

- Conversation lookup by user and update time
- Message lookup by conversation and creation time

Conversation APIs can:

- List the current user's conversations
- Fetch a conversation and its ordered messages
- Delete an owned conversation

`ConversationService.process_message` is designed to:

1. Create or validate a conversation.
2. Load up to 10 recent messages.
3. Persist the user question.
4. Retrieve PDF chunks.
5. Generate a history-aware answer.
6. Persist the assistant answer.
7. Return the answer and citations.

However, this service is not currently called by `chat.py`, so `/api/chat` does not persist conversations or pass conversation history.

## 12. Document Metadata Persistence

`Document` is a SQL entity intended to track:

- UUID string document ID
- Owner Entra user ID
- Original filename
- Server storage path
- File size
- Status
- Creation/update timestamps

`DocumentRepository` provides:

- Create
- Owner-scoped lookup
- Owner-scoped listing
- Owner-scoped deletion

The current upload implementation stores files and returns IDs but does not create a `Document` record by default. The alternate document routes in `upload.py` expect database-backed document metadata but are not fully integrated with the existing upload route.

## 13. API Surface

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Health status and authenticated user ID |
| `POST` | `/api/documents/upload` | Upload a PDF |
| `POST` | `/api/documents/{document_id}/extract` | Extract page text |
| `POST` | `/api/documents/{document_id}/chunks` | Split PDF into chunks |
| `POST` | `/api/documents/{document_id}/prepare-indexing` | Chunk, embed, and index a PDF |
| `POST` | `/api/search` | Hybrid document search |
| `POST` | `/api/chat` | Retrieval-augmented chat |
| `GET` | `/api/conversations` | List owned conversations |
| `GET` | `/api/conversations/{conversation_id}` | Get an owned conversation |
| `DELETE` | `/api/conversations/{conversation_id}` | Delete an owned conversation |

The duplicate extraction and indexing routes currently present in `upload.py` use a database-backed design and are in addition to the earlier filesystem-only routes.

## 14. Request Flows

### 14.1 Plain search

```mermaid
flowchart LR
    A[JWT client] --> B[POST /api/search]
    B --> C[Validate query]
    C --> D[Generate query embedding]
    D --> E[Azure AI Search hybrid query]
    E --> F[Ranked chunks]
    F --> G[JSON search response]
```

### 14.2 Chat

```mermaid
flowchart LR
    A[JWT client] --> B[POST /api/chat]
    B --> C[Validate question]
    C --> D[Generate query embedding]
    D --> E[Retrieve chunks]
    E --> F[Build grounded prompt]
    F --> G[Azure chat model]
    G --> H[Answer plus source metadata]
```

### 14.3 Intended persisted chat

```mermaid
flowchart LR
    A[JWT client] --> B[ConversationService]
    B --> C[Get or create conversation]
    C --> D[Load recent messages]
    D --> E[Save user message]
    E --> F[Retrieve PDF context]
    F --> G[Generate answer with history]
    G --> H[Save assistant message]
    H --> I[Conversation response]
```

## 15. Data and Secret Boundaries

- User bearer tokens are verified using tenant JWKS keys.
- Azure OpenAI and Azure AI Search credentials are loaded from environment settings.
- API keys and connection strings must remain outside source control.
- PDFs are stored on the local backend filesystem.
- SQL persistence stores conversation metadata/messages and intended document metadata.
- Azure AI Search stores document text chunks and embeddings.
- Local index fallback stores document text and embeddings in `backend/data/local_index.json`.
- Mock embeddings and local search are development/testing utilities, not production search implementations.

## 16. Current Implementation State and Known Gaps

The architecture contains both an older filesystem/local-index implementation and a newer authenticated/SQL/Azure implementation. These layers are not fully reconciled.

Important gaps:

1. **Upload module integration is incomplete.** `app/api/upload.py` contains duplicate route implementations and database imports that are not included in the top import block. The later routes reference `Session`, `Depends`, `get_db`, and `get_current_user`, which are not imported, and the duplicate `/prepare-indexing` decorators can also produce route conflicts.
2. **Database-backed document upload is incomplete.** The upload route saves a file but does not call `DocumentRepository.create`.
3. **The SQL schema is not created automatically.** No `Base.metadata.create_all(...)` or migration setup exists.
4. **Chat does not use conversation persistence.** `/api/chat` calls retrieval and answer generation directly and ignores `conversation_id` and `ConversationService`.
5. **Health is protected inconsistently.** The main module comment calls it public, but the health router has `get_current_user`.
6. **Settings and examples are incomplete.** `.env.example` does not contain all variables required by `settings.py`.
7. **Runtime dependency mismatch is possible.** `PyJWT[crypto]` is declared, but `jwt` was unavailable in the checked virtual environment.
8. **Azure indexing/embedding variables must be valid.** Embeddings are hard-coded to 1,536 dimensions and the Azure index uses the same dimension.
9. **No test suite coverage exists yet.** `backend/tests` contains only `.gitkeep`; the root scripts are manual demonstrations rather than pytest assertions.
10. **The local fallback is not wired into production search.** It uses JSON and keyword overlap, while live APIs use Azure AI Search.
11. **Search authorization is not document-owner-aware.** Azure records do not currently include or filter on an owner user ID, so document scoping depends on caller-supplied `document_id` and not database ownership.

## 17. Local Development Prerequisites

Minimum setup:

1. Create `backend/.env` from the required settings.
2. Install requirements:

   ```powershell
   cd C:\langchain101\backend
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

3. Configure:
   - Azure OpenAI base URL and credentials
   - Azure OpenAI embedding and chat deployments
   - Azure AI Search endpoint, key, and index name
   - Entra tenant and API audience
   - SQLAlchemy SQL Server/ODBC connection URL
4. Create the Azure AI Search index:

   ```powershell
   python scripts/create_search_index.py
   ```

5. Provision the SQL schema externally.
6. Start the API:

   ```powershell
   uvicorn app.main:app --reload
   ```

## 18. Design Summary

The core operational design is:

```text
PDF
  -> page extraction
  -> character chunks
  -> Azure OpenAI embeddings
  -> Azure AI Search records
  -> hybrid retrieval
  -> grounded Azure chat completion
  -> answer plus source citations
```

The persistence design is intended to add:

```text
Entra user
  -> owned document metadata
  -> owned conversation
  -> ordered conversation messages
```

The repository demonstrates a strong separation of concerns and the main RAG components are modular, but the document and conversation persistence layers require final integration and startup/schema work before the application is deployment-ready.
