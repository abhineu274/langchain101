from app.rag.azure_search_service import create_search_index


if __name__ == "__main__":
    index = create_search_index()

    print("Azure AI Search index created successfully.")
    print("Index name:", index.name)