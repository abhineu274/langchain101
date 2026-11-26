
from langchain_openai import OpenAIEmbeddings

from app.config.settings import settings


def get_embedding_model() -> OpenAIEmbeddings:
    """
    Create the LangChain embedding client using
    our existing Azure AI Foundry deployment.
    """

    return OpenAIEmbeddings(
        model=settings.azure_openai_embedding_model,
        base_url=settings.azure_openai_base_url,
        api_key=settings.azure_openai_api_key,
        dimensions=1536,
        check_embedding_ctx_length=False,
        max_retries=2,
        request_timeout=30
    )


def generate_embeddings(texts: list[str]) -> list[list[float]]:
    """
    Generate embeddings for multiple text chunks.

    Used during PDF ingestion.
    """

    if not texts:
        raise ValueError("Text list cannot be empty.")

    cleaned_texts = [text.strip() for text in texts]

    if any(not text for text in cleaned_texts):
        raise ValueError("Input texts cannot contain empty values.")

    embedding_model = get_embedding_model()

    return embedding_model.embed_documents(cleaned_texts)


def generate_query_embedding(text: str) -> list[float]:
    """
    Generate an embedding for a user's question.

    Used during semantic search.
    """

    if not text or not text.strip():
        raise ValueError("Query cannot be empty.")

    embedding_model = get_embedding_model()

    return embedding_model.embed_query(text.strip())
