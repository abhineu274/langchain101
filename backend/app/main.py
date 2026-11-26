
from fastapi import FastAPI

from app.api.health import router as health_router
from app.api.upload import router as upload_router
from app.api.search import router as search_router
from app.api.chat import router as chat_router

app = FastAPI(
    title="Secure Enterprise PDF Intelligence Assistant",
    description="An enterprise PDF question-answering application powered by RAG.",
    version="1.0.0"
)


# Register API routers
app.include_router(health_router)

app.include_router(
    upload_router,
    prefix="/api/documents",
    tags=["Documents"]
)

app.include_router(
    search_router,
    prefix="/api",
    tags=["Search"]
)

app.include_router(
    chat_router,
    prefix="/api",
    tags=["Chat"]
)

@app.get("/")
def root():
    return {
        "message": "Welcome to Secure Enterprise PDF Intelligence Assistant"
    }
