"""Shared medical knowledge document metadata model (no personal data)."""

from app.extensions import db
from app.models.user import PK_TYPE, utc_now


class KnowledgeDocument(db.Model):
    """Metadata for admin-uploaded medical reference PDFs."""

    __tablename__ = "knowledge_documents"

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    title = db.Column(db.String(200), nullable=False)
    publisher = db.Column(db.String(150), nullable=False)
    source_url = db.Column(db.String(500), nullable=False)
    publication_year = db.Column(db.SmallInteger, nullable=True)
    file_hash = db.Column(db.String(64), nullable=False, unique=True)
    stored_name = db.Column(db.String(100), nullable=False)
    page_count = db.Column(db.Integer, nullable=True)
    chunk_count = db.Column(db.Integer, nullable=True)
    status = db.Column(
        db.Enum("processing", "ready", "failed", name="knowledge_doc_status"),
        nullable=False,
        default="processing",
        server_default="processing",
    )
    error_message = db.Column(db.String(500), nullable=True)
    uploaded_by = db.Column(
        PK_TYPE,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utc_now, onupdate=utc_now
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "publisher": self.publisher,
            "source_url": self.source_url,
            "publication_year": self.publication_year,
            "page_count": self.page_count,
            "chunk_count": self.chunk_count,
            "status": self.status,
            "error_message": self.error_message,
            "created_at": self.created_at.isoformat() + "Z" if self.created_at else None,
        }
