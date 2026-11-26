
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter


def split_documents(
    documents: list[Document],
    chunk_size: int = 1000,
    chunk_overlap: int = 200
) -> list[Document]:
    """
    Split page-wise LangChain Documents into smaller chunks.

    Original metadata such as filename and page number
    is preserved in every resulting chunk.
    """

    if chunk_size <= 0:
        raise ValueError("Chunk size must be greater than zero.")

    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError(
            "Chunk overlap must be non-negative and smaller than chunk size."
        )

    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len,
        separators=["\n\n", "\n", " ", ""],
        add_start_index=True
    )

    # Split the documents while preserving their metadata
    chunks = text_splitter.split_documents(documents)

    # Add a unique ID to every chunk
    for index, chunk in enumerate(chunks, start=1):
        chunk.metadata["chunk_id"] = f"chunk-{index}"

    return chunks
