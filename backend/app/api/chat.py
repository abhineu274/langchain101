
from fastapi import APIRouter, HTTPException

from app.models.schemas import ChatRequest, ChatResponse
from app.rag.azure_search_service import hybrid_search
from app.rag.answer_generation import generate_answer


router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
def chat_with_documents(request: ChatRequest):

    try:
        # Step 1: Retrieve relevant document chunks
        retrieved_documents = hybrid_search(
            query=request.question,
            top_k=request.top_k,
            document_id=request.document_id
        )

        # Step 2: Generate grounded answer
        answer = generate_answer(
            question=request.question,
            retrieved_documents=retrieved_documents
        )

        # Step 3: Prepare source citations
        sources = [
            {
                "document_id": document["document_id"],
                "source": document["source"],
                "page_number": document["page_number"],
                "chunk_id": document["chunk_id"],
                "score": document["score"]
            }
            for document in retrieved_documents
        ]

        # Step 4: Return response
        return {
            "question": request.question,
            "answer": answer,
            "total_sources": len(sources),
            "sources": sources
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Chat processing failed: {str(error)}"
        )
