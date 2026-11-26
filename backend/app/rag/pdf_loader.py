
from pathlib import Path

from pypdf import PdfReader
from langchain_core.documents import Document


def load_pdf(file_path: str) -> list[Document]:
    """
    Extract text from a PDF and return one LangChain
    Document object per page.
    """

    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError("PDF file not found.")

    reader = PdfReader(str(path))

    if reader.is_encrypted:
        raise ValueError("Encrypted PDFs are not supported yet.")

    documents = []

    total_pages = len(reader.pages)

    for page_number, page in enumerate(reader.pages, start=1):

        extracted_text = page.extract_text() or ""

        document = Document(
            page_content=extracted_text,
            metadata={
                "source": path.name,
                "page": page_number,
                "total_pages": total_pages
            }
        )

        documents.append(document)

    return documents
