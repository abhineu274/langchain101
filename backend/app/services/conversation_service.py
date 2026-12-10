import uuid

from sqlalchemy.orm import Session

from app.repositories.conversation_repository import (
    ConversationRepository,
)
from app.rag.azure_search_service import hybrid_search
from app.rag.answer_generation import generate_answer


class ConversationService:

    @staticmethod
    def process_message(
        db: Session,
        user_id: str,
        question: str,
        conversation_id: uuid.UUID | None = None,
        document_id: str | None = None,
        top_k: int = 5,
    ) -> dict:

        if not user_id or not user_id.strip():
            raise ValueError("User ID is required.")

        if not question or not question.strip():
            raise ValueError("Question cannot be empty.")

        question = question.strip()

        # 1. Create a new conversation or validate an existing one.
        if conversation_id is None:
            conversation = ConversationRepository.create_conversation(
                db=db,
                user_id=user_id,
                title=question[:100],
            )
            conversation_id = conversation.id

        else:
            conversation = ConversationRepository.get_conversation(
                db=db,
                conversation_id=conversation_id,
                user_id=user_id,
            )

            if conversation is None:
                raise LookupError("Conversation not found.")

        # 2. Retrieve previous messages before saving the new question.
        previous_messages = (
            ConversationRepository.get_recent_messages(
                db=db,
                conversation_id=conversation_id,
                user_id=user_id,
                limit=10,
            )
        )

        history = [
            {
                "role": message.role,
                "content": message.content,
            }
            for message in previous_messages
        ]

        # 3. Save the user's question.
        ConversationRepository.add_message(
            db=db,
            conversation_id=conversation_id,
            user_id=user_id,
            role="user",
            content=question,
        )

        # 4. Retrieve relevant PDF chunks.
        retrieved_documents = hybrid_search(
            query=question,
            top_k=top_k,
            document_id=document_id,
        )

        # 5. Generate an answer using history and retrieved context.
        answer = generate_answer(
            question=question,
            retrieved_documents=retrieved_documents,
            conversation_history=history,
        )

        # 6. Save the assistant's response.
        ConversationRepository.add_message(
            db=db,
            conversation_id=conversation_id,
            user_id=user_id,
            role="assistant",
            content=answer,
        )

        # 7. Return the conversation response.
        return {
            "conversation_id": str(conversation_id),
            "question": question,
            "answer": answer,
            "total_sources": len(retrieved_documents),
            "sources": [
                {
                    "document_id": document["document_id"],
                    "source": document["source"],
                    "page_number": document["page_number"],
                    "chunk_id": document["chunk_id"],
                    "score": document["score"],
                }
                for document in retrieved_documents
            ],
        }