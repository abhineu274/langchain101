import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.conversation import (
    Conversation,
    ConversationMessage,
)


class ConversationRepository:

    @staticmethod
    def create_conversation(
        db: Session,
        user_id: str,
        title: str = "New conversation",
    ) -> Conversation:

        conversation = Conversation(
            user_id=user_id,
            title=title,
        )

        db.add(conversation)
        db.commit()
        db.refresh(conversation)

        return conversation

    @staticmethod
    def get_conversation(
        db: Session,
        conversation_id: uuid.UUID,
        user_id: str,
    ) -> Conversation | None:

        statement = select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id,
        )

        return db.scalar(statement)

    @staticmethod
    def add_message(
        db: Session,
        conversation_id: uuid.UUID,
        user_id: str,
        role: str,
        content: str,
    ) -> ConversationMessage:

        if role not in {"user", "assistant"}:
            raise ValueError("Invalid message role.")

        if not content or not content.strip():
            raise ValueError("Message content cannot be empty.")

        conversation = ConversationRepository.get_conversation(
            db=db,
            conversation_id=conversation_id,
            user_id=user_id,
        )

        if conversation is None:
            raise LookupError("Conversation not found.")

        message = ConversationMessage(
            conversation_id=conversation_id,
            role=role,
            content=content.strip(),
        )

        try:
            db.add(message)
            db.commit()
            db.refresh(message)
            return message
        except Exception:
            db.rollback()
            raise

    @staticmethod
    def get_recent_messages(
        db: Session,
        conversation_id: uuid.UUID,
        user_id: str,
        limit: int = 10,
    ) -> list[ConversationMessage]:

        if not 1 <= limit <= 100:
            raise ValueError("Message limit must be between 1 and 100.")

        conversation = ConversationRepository.get_conversation(
            db=db,
            conversation_id=conversation_id,
            user_id=user_id,
        )

        if conversation is None:
            raise LookupError("Conversation not found.")

        statement = (
            select(ConversationMessage)
            .where(
                ConversationMessage.conversation_id == conversation_id
            )
            .order_by(ConversationMessage.created_at.desc())
            .limit(limit)
        )

        messages = list(db.scalars(statement).all())

        return list(reversed(messages))