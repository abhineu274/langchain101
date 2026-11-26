
from app.rag.local_search import save_records, search_documents


sample_records = [
    {
        "id": "doc-1-chunk-1",
        "document_id": "doc-1",
        "content": "Employees are eligible for 20 days of annual leave.",
        "source": "employee-policy.pdf",
        "page_number": 3,
        "chunk_id": "chunk-1",
        "embedding": [0.1, 0.2]
    },
    {
        "id": "doc-1-chunk-2",
        "document_id": "doc-1",
        "content": "Employees receive health insurance coverage.",
        "source": "employee-policy.pdf",
        "page_number": 4,
        "chunk_id": "chunk-2",
        "embedding": [0.3, 0.4]
    }
]

# Save records
saved_count = save_records(sample_records)
print("Records saved:", saved_count)

# Search records
results = search_documents(
    query="annual leave days",
    top_k=3
)

print("\nSearch results:")

for result in results:
    print("Content:", result["content"])
    print("Page:", result["page_number"])
    print("Score:", result["score"])
