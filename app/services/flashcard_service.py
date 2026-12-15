from dataclasses import dataclass
import math
import re

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.http_utils import as_str, escape_like, has_control_chars
from app.models import Flashcard
from app.services.folder_service import (
    FolderError,
    ensure_default_folder,
    get_user_folder,
    invalidate_folder_cache,
)

DEFAULT_CARD_COLOR = "#FAF7F0"
CARDS_PER_PAGE = 20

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
MAX_SEARCH_LENGTH = 100
MIN_BORDER_RADIUS = 0
MAX_BORDER_RADIUS = 16
DEFAULT_BORDER_RADIUS = 2
VALID_SORT_ORDERS = {"recent", "asc", "desc"}


class FlashcardError(Exception):
    """Erro de domínio para validação ou permissão em operações de flashcard."""

    def __init__(self, message: str, status_code: int = 400, field: str | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.field = field


def normalize_hex_color(value, field: str) -> str:
    """Valida estritamente formato #RRGGBB para evitar valores CSS inválidos."""
    if value is None:
        return DEFAULT_CARD_COLOR
    if not isinstance(value, str):
        raise FlashcardError(
            "Informe uma cor hexadecimal válida no formato #RRGGBB.",
            status_code=400,
            field=field,
        )

    raw = value.strip()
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
    if not isinstance(hex_color, str) or not _HEX_COLOR_RE.match(hex_color):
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
    # Rejeita bool e float explicitamente (evita True -> 1 e truncamento silencioso 8.7 -> 8).
    if isinstance(value, (bool, float)):
        raise FlashcardError(
            f"O arredondamento deve ser um número entre {MIN_BORDER_RADIUS} e {MAX_BORDER_RADIUS}px.",
            status_code=400,
            field="border_radius",
        )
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


def _validate_card_fields(
    title,
    front,
    back,
    front_color,
    back_color,
    border_radius,
) -> tuple[str, str, str, str, str, int]:
    clean_title = as_str(title).strip()
    clean_front = as_str(front).strip()
    clean_back = as_str(back).strip()

    if not clean_title or len(clean_title) > MAX_TITLE_LENGTH or has_control_chars(clean_title):
        raise FlashcardError(
            f"O nome do card deve ter entre 1 e {MAX_TITLE_LENGTH} caracteres válidos.",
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
    return clean_title, clean_front, clean_back, clean_front_color, clean_back_color, clean_radius


def get_user_flashcard(user_id: int, card_id: int) -> Flashcard:
    """Busca o card garantindo que pertence ao usuário autenticado (evita IDOR)."""
    card = db.session.scalar(
        select(Flashcard).where(Flashcard.id == card_id, Flashcard.user_id == user_id)
    )
    if card is None:
        raise FlashcardError("Flashcard não encontrado.", status_code=404)
    return card


def _ensure_unique_title(
    user_id: int,
    clean_title: str,
    exclude_card_id: int | None = None,
) -> None:
    """Impede nomes duplicados (case-insensitive com suporte a acentos) entre os cards do usuário."""
    # Compara via casefold() em Python porque o lower() padrão do SQLite só converte ASCII.
    target = clean_title.casefold()
    query = select(Flashcard.id, Flashcard.title).where(Flashcard.user_id == user_id)
    if exclude_card_id is not None:
        query = query.where(Flashcard.id != exclude_card_id)

    for _card_id, existing_title in db.session.execute(query).all():
        if (existing_title or "").strip().casefold() == target:
            raise FlashcardError(
                "Você já possui um card com esse nome.",
                status_code=409,
                field="title",
            )


def _resolve_folder_id(user_id: int, folder_id: int | None) -> int:
    """Garante que todo card fique vinculado a uma pasta do usuário (padrão: 'Principal')."""
    if folder_id is None:
        return ensure_default_folder(user_id).id
    try:
        return get_user_folder(user_id, folder_id).id
    except FolderError as exc:
        raise FlashcardError(exc.message, status_code=exc.status_code, field="folder_id") from exc


def create_flashcard(
    user_id: int,
    title,
    front,
    back,
    front_color=None,
    back_color=None,
    has_border: bool = True,
    border_radius=DEFAULT_BORDER_RADIUS,
    folder_id: int | None = None,
) -> Flashcard:
    (
        clean_title,
        clean_front,
        clean_back,
        clean_front_color,
        clean_back_color,
        clean_radius,
    ) = _validate_card_fields(title, front, back, front_color, back_color, border_radius)

    _ensure_unique_title(user_id, clean_title)
    resolved_folder_id = _resolve_folder_id(user_id, folder_id)

    card = Flashcard(
        user_id=user_id,
        title=clean_title,
        front=clean_front,
        back=clean_back,
        front_color=clean_front_color,
        back_color=clean_back_color,
        has_border=bool(has_border),
        border_radius=clean_radius,
        folder_id=resolved_folder_id,
    )
    db.session.add(card)
    try:
        db.session.commit()
    except IntegrityError as exc:
        # Trata condição de corrida caso dois cards com o mesmo nome sejam enviados juntos.
        db.session.rollback()
        raise FlashcardError(
            "Você já possui um card com esse nome.",
            status_code=409,
            field="title",
        ) from exc
    invalidate_folder_cache(user_id)
    return card


def update_flashcard(
    user_id: int,
    card_id: int,
    title,
    front,
    back,
    front_color=None,
    back_color=None,
    has_border: bool = True,
    border_radius=DEFAULT_BORDER_RADIUS,
    folder_id: int | None = None,
) -> Flashcard:
    card = get_user_flashcard(user_id, card_id)
    (
        clean_title,
        clean_front,
        clean_back,
        clean_front_color,
        clean_back_color,
        clean_radius,
    ) = _validate_card_fields(title, front, back, front_color, back_color, border_radius)

    _ensure_unique_title(user_id, clean_title, exclude_card_id=card.id)
    resolved_folder_id = _resolve_folder_id(user_id, folder_id)

    card.title = clean_title
    card.front = clean_front
    card.back = clean_back
    card.front_color = clean_front_color
    card.back_color = clean_back_color
    card.has_border = bool(has_border)
    card.border_radius = clean_radius
    card.folder_id = resolved_folder_id
    try:
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise FlashcardError(
            "Você já possui um card com esse nome.",
            status_code=409,
            field="title",
        ) from exc
    invalidate_folder_cache(user_id)
    return card


def delete_flashcard(user_id: int, card_id: int) -> None:
    card = get_user_flashcard(user_id, card_id)
    db.session.delete(card)
    db.session.commit()
    invalidate_folder_cache(user_id)


@dataclass(frozen=True)
class FlashcardPage:
    items: list[Flashcard]
    page: int
    per_page: int
    total: int
    total_pages: int
    has_any_cards: bool

    @property
    def has_prev(self) -> bool:
        return self.page > 1

    @property
    def has_next(self) -> bool:
        return self.page < self.total_pages

    def page_numbers(self) -> list[int | None]:
        """Gera lista compacta de páginas (None indica reticências) para a barra de paginação."""
        if self.total_pages <= 7:
            return list(range(1, self.total_pages + 1))

        pages: list[int | None] = [1]
        start = max(2, self.page - 1)
        end = min(self.total_pages - 1, self.page + 1)

        if start > 2:
            pages.append(None)
        pages.extend(range(start, end + 1))
        if end < self.total_pages - 1:
            pages.append(None)
        pages.append(self.total_pages)
        return pages


def paginate_user_flashcards(
    user_id: int,
    page: int = 1,
    per_page: int = CARDS_PER_PAGE,
    search: str | None = None,
    sort: str = "recent",
    folder_id: int | None = None,
) -> FlashcardPage:
    """Retorna uma página de flashcards do usuário (limite padrão: 20 por página)."""
    clean_search = as_str(search).strip()[:MAX_SEARCH_LENGTH]
    clean_sort = sort if sort in VALID_SORT_ORDERS else "recent"

    base_filters = [Flashcard.user_id == user_id]
    if folder_id is not None:
        base_filters.append(Flashcard.folder_id == folder_id)

    filters = list(base_filters)
    if clean_search:
        # Escapa curingas LIKE (% e _) para pesquisar literalmente o texto digitado.
        filters.append(Flashcard.title.ilike(f"%{escape_like(clean_search)}%", escape="\\"))

    if clean_sort == "asc":
        order_clauses = (func.lower(Flashcard.title).asc(), Flashcard.id.asc())
    elif clean_sort == "desc":
        order_clauses = (func.lower(Flashcard.title).desc(), Flashcard.id.desc())
    else:
        order_clauses = (Flashcard.created_at.desc(), Flashcard.id.desc())

    total = db.session.scalar(select(func.count(Flashcard.id)).where(*filters)) or 0

    # Evita consulta redundante: sem filtro de busca (ou quando há resultados), total > 0 já responde.
    if total > 0:
        has_any_cards = True
    elif clean_search:
        has_any_cards = db.session.scalar(select(Flashcard.id).where(*base_filters).limit(1)) is not None
    else:
        has_any_cards = False

    total_pages = max(1, math.ceil(total / per_page))
    # Garante que páginas fora do intervalo (ex.: após excluir o 21º card) caiam na última válida.
    safe_page = min(max(1, page), total_pages)
    offset = (safe_page - 1) * per_page

    if total == 0:
        items: list[Flashcard] = []
    else:
        items = list(
            db.session.scalars(
                select(Flashcard)
                .where(*filters)
                .order_by(*order_clauses)
                .limit(per_page)
                .offset(offset)
            ).all()
        )

    return FlashcardPage(
        items=items,
        page=safe_page,
        per_page=per_page,
        total=total,
        total_pages=total_pages,
        has_any_cards=has_any_cards,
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
