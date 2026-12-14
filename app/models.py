from datetime import datetime, timezone
import hashlib

from flask_login import UserMixin
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)

    folders: Mapped[list["Folder"]] = relationship(
        "Folder",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    flashcards: Mapped[list["Flashcard"]] = relationship(
        "Flashcard",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        # Impede nomes de usuário duplicados (case-insensitive) diretamente no banco.
        Index("uq_users_name_lower", func.lower(name), unique=True),
    )

    @validates("email")
    def _normalize_email_field(self, _key: str, value: str) -> str:
        # Mantém e-mails sempre em minúsculas no banco para garantir uso consistente do índice único.
        return value.strip().lower() if isinstance(value, str) else value

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def session_token(self) -> str:
        """Impressão digital derivada do hash de senha para invalidar sessões ao trocar a senha."""
        return hashlib.sha256((self.password_hash or "").encode("utf-8")).hexdigest()[:16]

    def get_id(self) -> str:
        # Vincula o identificador de sessão do Flask-Login à senha atual (revoga cookies antigos ao alterar a senha).
        return f"{self.id}:{self.session_token()}"

    def __repr__(self) -> str:
        return f"<User {self.email}>"


class Folder(db.Model):
    __tablename__ = "folders"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(String(300), nullable=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    # Autorrelacionamento opcional: NULL representa categoria raiz; preenchido indica subpasta.
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("folders.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        onupdate=_utc_now,
        nullable=False,
    )

    user: Mapped["User"] = relationship("User", back_populates="folders")
    parent: Mapped["Folder | None"] = relationship(
        "Folder",
        remote_side=[id],
        back_populates="subfolders",
    )
    # `all, delete` (sem delete-orphan) permite mover uma subpasta para a raiz
    # (parent_id=None) sem que o ORM a exclua, mantendo a exclusão em cascata.
    subfolders: Mapped[list["Folder"]] = relationship(
        "Folder",
        back_populates="parent",
        cascade="all, delete",
        passive_deletes=True,
    )
    # Sem cascade de exclusão: ao apagar uma pasta, os cards ficam sem categoria (folder_id=NULL).
    flashcards: Mapped[list["Flashcard"]] = relationship(
        "Flashcard",
        back_populates="folder",
        passive_deletes=True,
    )

    __table_args__ = (
        # Impede pastas duplicadas (case-insensitive) no mesmo nível para o mesmo usuário.
        Index(
            "uq_folders_user_parent_name_lower",
            "user_id",
            func.coalesce(parent_id, 0),
            func.lower(name),
            unique=True,
        ),
    )

    def __repr__(self) -> str:
        return f"<Folder {self.name}>"


class Flashcard(db.Model):
    __tablename__ = "flashcards"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(120), nullable=False, default="", server_default="")
    front: Mapped[str] = mapped_column(Text, nullable=False)
    back: Mapped[str] = mapped_column(Text, nullable=False)
    front_color: Mapped[str] = mapped_column(
        String(7),
        nullable=False,
        default="#FAF7F0",
        server_default="#FAF7F0",
    )
    back_color: Mapped[str] = mapped_column(
        String(7),
        nullable=False,
        default="#FAF7F0",
        server_default="#FAF7F0",
    )
    has_border: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=true(),
    )
    border_radius: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=2,
        server_default="2",
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    # Pasta opcional: permite cards sem categoria e preserva o conteúdo se uma pasta for excluída.
    folder_id: Mapped[int | None] = mapped_column(
        ForeignKey("folders.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        onupdate=_utc_now,
        nullable=False,
    )

    user: Mapped["User"] = relationship("User", back_populates="flashcards")
    folder: Mapped["Folder | None"] = relationship("Folder", back_populates="flashcards")

    __table_args__ = (
        # Garante unicidade case-insensitive do título por usuário diretamente no banco.
        Index("uq_flashcards_user_title_lower", "user_id", func.lower(title), unique=True),
        CheckConstraint(
            "border_radius >= 0 AND border_radius <= 16",
            name="ck_flashcards_border_radius_range",
        ),
        CheckConstraint(
            "length(front_color) = 7 AND length(back_color) = 7",
            name="ck_flashcards_color_length",
        ),
    )

    def __repr__(self) -> str:
        return f"<Flashcard id={self.id}>"
