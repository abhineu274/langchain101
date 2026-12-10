from fastapi import FastAPI, Depends

from app.api.health import router as health_router
from app.api.upload import router as upload_router
from app.api.search import router as search_router
from app.api.chat import router as chat_router
from app.api.conversations import router as conversations_router

from app.security.authentication import get_current_user


app = FastAPI(
    title="Secure Enterprise PDF Intelligence Assistant",
    description="Enterprise PDF question-answering application powered by RAG.",
    version="1.0.0",
)

# Public endpoint — no authentication required
app.include_router(
    health_router,
)

# All document APIs require authentication
app.include_router(
    upload_router,
    prefix="/api/documents",
    tags=["Documents"],
    dependencies=[Depends(get_current_user)],
)

app.include_router(
    search_router,
    prefix="/api",
    tags=["Search"],
    dependencies=[Depends(get_current_user)],
)

app.include_router(
    chat_router,
    prefix="/api",
    tags=["Chat"],
    dependencies=[Depends(get_current_user)],
)

# Conversation endpoints already use get_current_user
app.include_router(
    conversations_router,
    prefix="/api",
    tags=["Conversations"],
)