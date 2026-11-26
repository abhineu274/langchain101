from langchain_core.documents import Document

from app.rag.chunking import split_documents
from app.services.embedding_service import generate_embeddings


def prepare_document_for_indexing(
    documents: list[Document],
    document_id: str
) -> list[dict]:

    if not documents:
        raise ValueError("No documents provided.")

    if not document_id:
        raise ValueError("Document ID is required.")

    chunks = split_documents(documents)

    if not chunks:
        raise ValueError("No text chunks were generated.")

    chunk_texts = [
        chunk.page_content
        for chunk in chunks
    ]

    vectors = generate_embeddings(chunk_texts)

    records = []

    for chunk, vector in zip(chunks, vectors):

        records.append({
            "id": f"{document_id}-{chunk.metadata['chunk_id']}",
            "document_id": document_id,
            "content": chunk.page_content,
            "source": chunk.metadata.get("source"),
            "page_number": chunk.metadata.get("page"),
            "chunk_id": chunk.metadata.get("chunk_id"),
            "embedding": vector
        })

    return records