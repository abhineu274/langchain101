from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.document import Document


class DocumentRepository:

    @staticmethod
    def create(
        db: Session,
        owner_user_id: str,
        filename: str,
        storage_path: str,
        file_size: int,
    ) -> Document:

        document = Document(
            owner_user_id=owner_user_id,
            filename=filename,
            storage_path=storage_path,
            file_size=file_size,
            status="uploaded",
        )

        try:
            db.add(document)
            db.commit()
            db.refresh(document)
            return document

        except Exception:
            db.rollback()
            raise

    @staticmethod
    def get_by_id(
        db: Session,
        document_id: str,
        owner_user_id: str,
    ) -> Document | None:

        statement = select(Document).where(
            Document.id == document_id,
            Document.owner_user_id == owner_user_id,
        )

        return db.scalar(statement)

    @staticmethod
    def list_by_owner(
        db: Session,
        owner_user_id: str,
    ) -> list[Document]:

        statement = (
            select(Document)
            .where(Document.owner_user_id == owner_user_id)
            .order_by(Document.created_at.desc())
        )

        return list(db.scalars(statement).all())

    @staticmethod
    def delete(
        db: Session,
        document_id: str,
        owner_user_id: str,
    ) -> bool:

        document = DocumentRepository.get_by_id(
            db,
            document_id,
            owner_user_id,
        )

        if document is None:
            return False

        try:
            db.delete(document)
            db.commit()
            return True

        except Exception:
            db.rollback()
            raise