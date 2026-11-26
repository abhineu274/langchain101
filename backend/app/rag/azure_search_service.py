from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex,
    SearchField,
    SearchFieldDataType,
    SearchableField,
    SimpleField,
    VectorSearch,
    HnswAlgorithmConfiguration,
    VectorSearchProfile,
)
from azure.search.documents.models import VectorizedQuery

from app.config.settings import settings
from app.services.embedding_service import generate_query_embedding


DIMENSIONS = 1536


def get_index_client() -> SearchIndexClient:
    return SearchIndexClient(
        endpoint=settings.azure_search_endpoint,
        credential=AzureKeyCredential(settings.azure_search_api_key)
    )


def get_search_client() -> SearchClient:
    return SearchClient(
        endpoint=settings.azure_search_endpoint,
        index_name=settings.azure_search_index_name,
        credential=AzureKeyCredential(settings.azure_search_api_key)
    )


def create_search_index():
    index_client = get_index_client()

    fields = [
        SimpleField(
            name="id",
            type=SearchFieldDataType.String,
            key=True
        ),
        SimpleField(
            name="document_id",
            type=SearchFieldDataType.String,
            filterable=True
        ),
        SearchableField(
            name="content",
            type=SearchFieldDataType.String
        ),
        SimpleField(
            name="source",
            type=SearchFieldDataType.String,
            filterable=True
        ),
        SimpleField(
            name="page_number",
            type=SearchFieldDataType.Int32,
            filterable=True,
            sortable=True
        ),
        SimpleField(
            name="chunk_id",
            type=SearchFieldDataType.String,
            filterable=True
        ),
        SearchField(
            name="embedding",
            type=SearchFieldDataType.Collection(
                SearchFieldDataType.Single
            ),
            searchable=True,
            vector_search_dimensions=DIMENSIONS,
            vector_search_profile_name="pdf-vector-profile"
        )
    ]

    vector_search = VectorSearch(
        algorithms=[
            HnswAlgorithmConfiguration(
                name="pdf-hnsw"
            )
        ],
        profiles=[
            VectorSearchProfile(
                name="pdf-vector-profile",
                algorithm_configuration_name="pdf-hnsw"
            )
        ]
    )

    index = SearchIndex(
        name=settings.azure_search_index_name,
        fields=fields,
        vector_search=vector_search
    )

    return index_client.create_or_update_index(index)


def upload_records(records: list[dict]) -> int:
    if not records:
        raise ValueError("No records provided.")

    client = get_search_client()

    results = client.upload_documents(documents=records)

    failed = [
        result for result in results
        if not result.succeeded
    ]

    if failed:
        raise RuntimeError(
            f"{len(failed)} document records failed to upload."
        )

    return len(results)


def hybrid_search(
    query: str,
    top_k: int = 3,
    document_id: str | None = None
) -> list[dict]:

    if not query or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if top_k <= 0:
        raise ValueError("top_k must be greater than zero.")

    query_vector = generate_query_embedding(query)

    vector_query = VectorizedQuery(
        vector=query_vector,
        k_nearest_neighbors=top_k,
        fields="embedding"
    )

    search_filter = None

    if document_id:
        safe_document_id = document_id.replace("'", "''")
        search_filter = f"document_id eq '{safe_document_id}'"

    client = get_search_client()

    results = client.search(
        search_text=query,
        vector_queries=[vector_query],
        filter=search_filter,
        top=top_k,
        select=[
            "id",
            "document_id",
            "content",
            "source",
            "page_number",
            "chunk_id"
        ]
    )

    return [
        {
            "id": result["id"],
            "document_id": result["document_id"],
            "content": result["content"],
            "source": result["source"],
            "page_number": result["page_number"],
            "chunk_id": result["chunk_id"],
            "score": result.get("@search.score")
        }
        for result in results
    ]