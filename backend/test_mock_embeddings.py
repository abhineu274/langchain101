
from app.services.mock_embedding_service import (
    generate_mock_embeddings,
    generate_mock_query_embedding
)


# Test document embeddings
texts = [
    "Employees are eligible for 20 days of annual leave.",
    "Health insurance coverage is provided to employees."
]

document_vectors = generate_mock_embeddings(texts)

print("Number of document vectors:", len(document_vectors))
print("First vector dimensions:", len(document_vectors[0]))


# Test query embedding
query = "How many annual leave days are available?"

query_vector = generate_mock_query_embedding(query)

print("Query vector dimensions:", len(query_vector))
