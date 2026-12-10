from fastapi import APIRouter, Depends

from app.security.authentication import get_current_user

router = APIRouter()


@router.get("/health")
def health_check(
    current_user: dict = Depends(get_current_user),
):
    return {
        "status": "healthy",
        "authenticated_user": current_user["user_id"],
    }