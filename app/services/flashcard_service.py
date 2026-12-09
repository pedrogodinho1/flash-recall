import re

from sqlalchemy import select

from app.extensions import db
from app.models import Flashcard, Folder

DEFAULT_CARD_COLOR = "#FAF7F0"

# Paleta editorial dessaturada oferecida por padrão no seletor de cores.
PRESET_CARD_COLORS: tuple[tuple[str, str], ...] = (
    ("#FAF7F0", "Papel"),
    ("#A6BC9E", "Sálvia"),
    ("#D8AF5E", "Ocre"),
    ("#CA7E5F", "Terracota"),
    ("#93ABBF", "Ardósia"),
    ("#2F3132", "Carvão"),
)

_HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
MAX_TITLE_LENGTH = 70
MAX_CONTENT_LENGTH = 200
MIN_BORDER_RADIUS = 0
MAX_BORDER_RADIUS = 16
DEFAULT_BORDER_RADIUS = 2


class FlashcardError(Exception):
    """Erro de domínio para validação ou permissão em operações de flashcard."""

    def __init__(self, message: str, status_code: int = 400, field: str | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.field = field


def normalize_hex_color(value: str | None, field: str) -> str:
    """Valida estritamente formato #RRGGBB para evitar valores CSS inválidos."""
    raw = (value or "").strip()
    if not raw:
        return DEFAULT_CARD_COLOR

    if len(raw) == 6 and not raw.startswith("#"):
        raw = f"#{raw}"

    if not _HEX_COLOR_RE.match(raw):
        raise FlashcardError(
            "Informe uma cor hexadecimal válida no formato #RRGGBB.",
            status_code=400,
            field=field,
        )
    return raw.upper()


def is_dark_color(hex_color: str | None) -> bool:
    """Calcula luminância perceptual para escolher tinta clara em fundos escuros."""
    if not hex_color or not _HEX_COLOR_RE.match(hex_color):
        return False
    r = int(hex_color[1:3], 16)
    g = int(hex_color[3:5], 16)
    b = int(hex_color[5:7], 16)
    luminance = 0.299 * r + 0.587 * g + 0.114 * b
    return luminance < 140


def normalize_border_radius(value) -> int:
    """Garante que o arredondamento fique dentro do limite permitido (0px a 16px)."""
    if value is None or value == "":
        return DEFAULT_BORDER_RADIUS
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise FlashcardError(
            f"O arredondamento deve ser um número entre {MIN_BORDER_RADIUS} e {MAX_BORDER_RADIUS}px.",
            status_code=400,
            field="border_radius",
        ) from exc

    if parsed < MIN_BORDER_RADIUS or parsed > MAX_BORDER_RADIUS:
        raise FlashcardError(
            f"O arredondamento deve ficar entre {MIN_BORDER_RADIUS}px e {MAX_BORDER_RADIUS}px.",
            status_code=400,
            field="border_radius",
        )
    return parsed


def create_flashcard(
    user_id: int,
    title: str,
    front: str,
    back: str,
    front_color: str | None = None,
    back_color: str | None = None,
    has_border: bool = True,
    border_radius: int | str | None = DEFAULT_BORDER_RADIUS,
    folder_id: int | None = None,
) -> Flashcard:
    clean_title = (title or "").strip()
    clean_front = (front or "").strip()
    clean_back = (back or "").strip()

    if not clean_title or len(clean_title) > MAX_TITLE_LENGTH:
        raise FlashcardError(
            f"O nome do card deve ter entre 1 e {MAX_TITLE_LENGTH} caracteres.",
            status_code=400,
            field="title",
        )

    if not clean_front or len(clean_front) > MAX_CONTENT_LENGTH:
        raise FlashcardError(
            f"A frente do card deve ter entre 1 e {MAX_CONTENT_LENGTH} caracteres.",
            status_code=400,
            field="front",
        )

    if not clean_back or len(clean_back) > MAX_CONTENT_LENGTH:
        raise FlashcardError(
            f"O verso do card deve ter entre 1 e {MAX_CONTENT_LENGTH} caracteres.",
            status_code=400,
            field="back",
        )

    clean_front_color = normalize_hex_color(front_color, field="front_color")
    clean_back_color = normalize_hex_color(back_color, field="back_color")
    clean_radius = normalize_border_radius(border_radius)

    if folder_id is not None:
        folder = db.session.scalar(
            select(Folder.id).where(Folder.id == folder_id, Folder.user_id == user_id)
        )
        if folder is None:
            raise FlashcardError("Pasta não encontrada.", status_code=404, field="folder_id")

    card = Flashcard(
        user_id=user_id,
        title=clean_title,
        front=clean_front,
        back=clean_back,
        front_color=clean_front_color,
        back_color=clean_back_color,
        has_border=bool(has_border),
        border_radius=clean_radius,
        folder_id=folder_id,
    )
    db.session.add(card)
    db.session.commit()
    return card


def list_user_flashcards(user_id: int) -> list[Flashcard]:
    return list(
        db.session.scalars(
            select(Flashcard)
            .where(Flashcard.user_id == user_id)
            .order_by(Flashcard.created_at.desc(), Flashcard.id.desc())
        ).all()
    )


def serialize_flashcard(card: Flashcard) -> dict:
    return {
        "id": card.id,
        "title": card.title,
        "front": card.front,
        "back": card.back,
        "front_color": card.front_color,
        "back_color": card.back_color,
        "has_border": card.has_border,
        "border_radius": card.border_radius,
        "folder_id": card.folder_id,
        "created_at": card.created_at.isoformat() if card.created_at else None,
    }
