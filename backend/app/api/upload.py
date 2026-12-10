
import uuid
from pathlib import Path

from fastapi import APIRouter, UploadFile, HTTPException

from app.models.schemas import UploadResponse

from app.models.schemas import PDFExtractionResponse
from app.rag.pdf_loader import load_pdf

from app.rag.chunking import split_documents
from app.models.schemas import ChunkingResponse

from uuid import UUID

from app.rag.embedding_pipeline import prepare_document_for_indexing

from app.rag.local_search import save_records
from app.rag.azure_search_service import upload_records

from app.rag.pdf_loader import load_pdf
from app.repositories.document_repository import DocumentRepository
from app.rag.embedding_pipeline import prepare_document_for_indexing
from app.rag.azure_search_service import upload_records

router = APIRouter()

# Store uploaded PDFs inside the backend/uploads directory
UPLOAD_DIR = Path(__file__).resolve().parents[2] / "uploads"

# Maximum allowed PDF size: 10 MB
MAX_FILE_SIZE = 10 * 1024 * 1024

# Read the file in 1 MB chunks
CHUNK_SIZE = 1024 * 1024


@router.post("/upload", response_model=UploadResponse)
async def upload_pdf(file: UploadFile):

    # 1. Validate the filename extension
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are allowed."
        )

    document_id = str(uuid.uuid4())

    # Generate a safe server-side filename
    stored_filename = f"{document_id}.pdf"

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    file_path = UPLOAD_DIR / stored_filename

    total_size = 0
    first_chunk = True

    try:
        with file_path.open("wb") as destination:

            while True:

                chunk = await file.read(CHUNK_SIZE)

                if not chunk:
                    break

                # 2. Check the actual PDF file signature
                if first_chunk:
                    first_chunk = False

                    if not chunk.startswith(b"%PDF-"):
                        raise HTTPException(
                            status_code=400,
                            detail="Invalid PDF file."
                        )

                # 3. Enforce the maximum file size
                total_size += len(chunk)

                if total_size > MAX_FILE_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail="PDF size must not exceed 10 MB."
                    )

                destination.write(chunk)

        if total_size == 0:
            raise HTTPException(
                status_code=400,
                detail="Uploaded file is empty."
            )

        return UploadResponse(
            message="PDF uploaded successfully",
            document_id=document_id,
            filename=file.filename,
            file_size=total_size,
            status="uploaded"
        )

    except HTTPException:
        # Remove incomplete or invalid uploads
        file_path.unlink(missing_ok=True)
        raise

    except Exception:
        file_path.unlink(missing_ok=True)

        raise HTTPException(
            status_code=500,
            detail="An error occurred while uploading the PDF."
        )

    finally:
        await file.close()


@router.post(
    "/{document_id}/extract",
    response_model=PDFExtractionResponse
)
def extract_pdf_text(document_id: str):

    # Locate the uploaded PDF
    file_path = UPLOAD_DIR / f"{document_id}.pdf"

    if not file_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Uploaded document not found."
        )

    try:
        documents = load_pdf(str(file_path))

        pages = []

        for document in documents:
            pages.append({
                "page_number": document.metadata["page"],
                "text": document.page_content,
                "character_count": len(document.page_content)
            })

        extracted_pages = sum(
            1 for page in pages if page["text"].strip()
        )

        return PDFExtractionResponse(
            document_id=document_id,
            filename=file_path.name,
            total_pages=len(documents),
            extracted_pages=extracted_pages,
            pages=pages
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to extract PDF text."
        )


@router.post(
    "/{document_id}/chunks",
    response_model=ChunkingResponse
)
def chunk_pdf(document_id: str):

    # Locate the uploaded PDF
    file_path = UPLOAD_DIR / f"{document_id}.pdf"

    if not file_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Uploaded document not found."
        )

    try:
        # Step 1: Extract page-wise documents
        documents = load_pdf(str(file_path))

        # Step 2: Split documents into chunks
        chunks = split_documents(
            documents,
            chunk_size=1000,
            chunk_overlap=200
        )

        # Step 3: Prepare API response
        chunk_results = []

        for chunk in chunks:
            chunk_results.append({
                "chunk_id": chunk.metadata["chunk_id"],
                "page": chunk.metadata["page"],
                "source": chunk.metadata["source"],
                "start_index": chunk.metadata.get("start_index"),
                "character_count": len(chunk.page_content),
                "content": chunk.page_content
            })

        return ChunkingResponse(
            document_id=document_id,
            filename=file_path.name,
            total_chunks=len(chunks),
            chunk_size=1000,
            chunk_overlap=200,
            chunks=chunk_results
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to process document chunks."
        )



@router.post("/{document_id}/prepare-indexing")
def prepare_indexing(document_id: str):

    # Step 1: Validate document ID
    try:
        UUID(document_id)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid document ID."
        )

    # Step 2: Locate the uploaded PDF
    file_path = UPLOAD_DIR / f"{document_id}.pdf"

    if not file_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )

    try:
        # Step 3: Extract PDF pages
        documents = load_pdf(str(file_path))

        # Step 4: Generate chunks and embeddings
        records = prepare_document_for_indexing(
            documents=documents,
            document_id=document_id
        )

        # Step 5: Save records to local search index
        #saved_count = save_records(records)

        saved_count = upload_records(records)
        # Step 6: Return indexing summary
        return {
            "message": "Document prepared and saved successfully.",
            "document_id": document_id,
            "filename": file_path.name,
            "total_chunks": len(records),
            "saved_records": saved_count,
            "embedding_dimensions": len(records[0]["embedding"]),
            "sample_record": {
                "id": records[0]["id"],
                "source": records[0]["source"],
                "page_number": records[0]["page_number"],
                "chunk_id": records[0]["chunk_id"],
                "content_preview": records[0]["content"][:200]
            }
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Document processing failed: {str(error)}"
        )


@router.post("/{document_id}/extract")
def extract_pdf(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    document = DocumentRepository.get_by_id(
        db=db,
        document_id=document_id,
        owner_user_id=current_user["user_id"],
    )

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        )

    try:
        pages = load_pdf(document.storage_path)

        return {
            "document_id": document.id,
            "filename": document.filename,
            "total_pages": len(pages),
            "extracted_pages": len(pages),
            "pages": [
                {
                    "page_number": page.metadata["page"],
                    "content": page.page_content,
                    "character_count": len(page.page_content),
                }
                for page in pages
            ],
        }

    except (FileNotFoundError, ValueError):
        raise HTTPException(
            status_code=400,
            detail="Unable to extract PDF content.",
        )

@router.post("/{document_id}/prepare-indexing")
def prepare_indexing(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    document = DocumentRepository.get_by_id(
        db=db,
        document_id=document_id,
        owner_user_id=current_user["user_id"],
    )

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        )

    try:
        pages = load_pdf(document.storage_path)

        records = prepare_document_for_indexing(
            documents=pages,
            document_id=document.id,
            allowed_user_ids=[current_user["user_id"]],
        )

        indexed_count = upload_records(records)

        return {
            "document_id": document.id,
            "status": "indexed",
            "total_chunks": indexed_count,
        }

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Document indexing failed.",
        )
    