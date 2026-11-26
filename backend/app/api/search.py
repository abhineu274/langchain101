from fastapi import APIRouter, HTTPException

from app.models.schemas import SearchRequest, SearchResponse
from app.rag.azure_search_service import hybrid_search


router = APIRouter()


@router.post("/search", response_model=SearchResponse)
def search_pdf_documents(request: SearchRequest):

    try:
        results = hybrid_search(
            query=request.query,
            top_k=request.top_k
        )

        return {
            "query": request.query,
            "total_results": len(results),
            "results": results
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Search failed: {str(error)}"
        )