
import hashlib
import math


EMBEDDING_DIMENSIONS = 1536


def _create_mock_vector(text: str) -> list[float]:
    """
    Generate a deterministic mock vector.

    This is only for local development and testing.
    It does NOT generate semantic embeddings.
    """

    if not text or not text.strip():
        raise ValueError("Text cannot be empty.")

    vector = []
    counter = 0

    while len(vector) < EMBEDDING_DIMENSIONS:
        value = f"{text}:{counter}".encode("utf-8")

        digest = hashlib.sha256(value).digest()

        for byte in digest:
            # Convert byte (0-255) into a float (-1 to 1)
            number = (byte / 127.5) - 1.0
            vector.append(number)

            if len(vector) == EMBEDDING_DIMENSIONS:
                break

        counter += 1

    # Normalize the vector
    magnitude = math.sqrt(sum(value * value for value in vector))

    return [value / magnitude for value in vector]


def generate_mock_embeddings(texts: list[str]) -> list[list[float]]:
    """
    Generate mock embeddings for multiple document chunks.
    """

    if not texts:
        raise ValueError("Text list cannot be empty.")

    return [_create_mock_vector(text) for text in texts]


def generate_mock_query_embedding(text: str) -> list[float]:
    """
    Generate a mock embedding for a user's question.
    """

    return _create_mock_vector(text)
