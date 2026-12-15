from collections.abc import Iterable

from flask import g, has_request_context
from sqlalchemy import delete as sa_delete, func, select
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.http_utils import as_str, has_control_chars
from app.models import Exercise, ExerciseCard, Flashcard, Folder
from app.services.flashcard_service import is_dark_color
from app.services.folder_service import DEFAULT_FOLDER_NAME

MIN_EXERCISE_CARDS = 5
MAX_EXERCISE_CARDS = 200
MAX_EXERCISE_NAME_LENGTH = 80
MAX_EXERCISE_ANSWER_LENGTH = 200


class ExerciseError(Exception):
    """Erro de domínio para validação ou permissão em operações de exercícios."""

    def __init__(self, message: str, status_code: int = 400, field: str | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.field = field


def invalidate_exercise_cache(user_id: int | None = None) -> None:
    """Limpa o cache de existência de exercícios na requisição atual após mutações."""
    if not has_request_context():
        return
    if user_id is None:
        g.pop("_has_exercise_cache", None)
        return
    cache = g.get("_has_exercise_cache")
    if isinstance(cache, dict):
        cache.pop(user_id, None)


def has_user_exercise(user_id: int) -> bool:
    """Verifica rapidamente se o usuário já possui ao menos um exercício (cache por requisição)."""
    if has_request_context():
        cache = g.get("_has_exercise_cache")
        if isinstance(cache, dict) and user_id in cache:
            return cache[user_id]

    exists = (
        db.session.scalar(
            select(Exercise.id).where(Exercise.user_id == user_id).limit(1)
        )
        is not None
    )

    if has_request_context():
        cache = g.setdefault("_has_exercise_cache", {})
        cache[user_id] = exists
    return exists


def _validate_exercise_name(raw_name) -> str:
    """Valida o nome obrigatório do exercício."""
    clean_name = as_str(raw_name).strip()
    if not clean_name or len(clean_name) > MAX_EXERCISE_NAME_LENGTH or has_control_chars(clean_name):
        raise ExerciseError(
            f"O nome do exercício é obrigatório e deve ter entre 1 e {MAX_EXERCISE_NAME_LENGTH} caracteres válidos.",
            status_code=400,
            field="name",
        )
    return clean_name


def _ensure_unique_exercise_name(
    user_id: int,
    clean_name: str,
    exclude_exercise_id: int | None = None,
) -> None:
    """Impede nomes duplicados (case-insensitive com suporte a acentos) entre os exercícios do usuário."""
    target = clean_name.casefold()
    query = select(Exercise.id, Exercise.name).where(Exercise.user_id == user_id)
    if exclude_exercise_id is not None:
        query = query.where(Exercise.id != exclude_exercise_id)

    for _ex_id, existing_name in db.session.execute(query).all():
        if (existing_name or "").strip().casefold() == target:
            raise ExerciseError(
                "Você já possui um exercício com esse nome.",
                status_code=409,
                field="name",
            )


def _parse_unique_card_ids(raw_card_ids) -> list[int]:
    """Extrai e deduplica IDs inteiros positivos preservando a ordem informada."""
    if raw_card_ids is None or isinstance(raw_card_ids, (str, bytes, dict)):
        raise ExerciseError(
            f"Selecione pelo menos {MIN_EXERCISE_CARDS} cards para criar o exercício.",
            status_code=400,
            field="card_ids",
        )
    if not isinstance(raw_card_ids, Iterable):
        raise ExerciseError(
            f"Selecione pelo menos {MIN_EXERCISE_CARDS} cards para criar o exercício.",
            status_code=400,
            field="card_ids",
        )

    ordered_ids: list[int] = []
    seen: set[int] = set()
    for item in raw_card_ids:
        if isinstance(item, (bool, float)):
            raise ExerciseError("Lista de cards inválida.", status_code=400, field="card_ids")
        try:
            parsed = int(item)
        except (TypeError, ValueError) as exc:
            raise ExerciseError("Lista de cards inválida.", status_code=400, field="card_ids") from exc
        if parsed <= 0:
            raise ExerciseError("Lista de cards inválida.", status_code=400, field="card_ids")
        if parsed not in seen:
            seen.add(parsed)
            ordered_ids.append(parsed)

    return ordered_ids


def get_user_exercise(user_id: int, exercise_id: int) -> Exercise:
    """Busca o exercício garantindo que pertence ao usuário autenticado (anti-IDOR)."""
    exercise = db.session.scalar(
        select(Exercise).where(Exercise.id == exercise_id, Exercise.user_id == user_id)
    )
    if exercise is None:
        raise ExerciseError("Exercício não encontrado.", status_code=404)
    return exercise


def list_user_exercises(user_id: int) -> list[dict]:
    """Lista todos os exercícios do usuário com contagem de cards em uma única consulta."""
    rows = db.session.execute(
        select(
            Exercise.id,
            Exercise.name,
            Exercise.created_at,
            func.count(ExerciseCard.id).label("card_count"),
        )
        .outerjoin(ExerciseCard, ExerciseCard.exercise_id == Exercise.id)
        .where(Exercise.user_id == user_id)
        .group_by(Exercise.id, Exercise.name, Exercise.created_at)
        .order_by(Exercise.created_at.desc(), Exercise.id.desc())
    ).all()

    return [
        {
            "id": row.id,
            "name": row.name,
            "card_count": int(row.card_count or 0),
            "created_at": row.created_at,
        }
        for row in rows
    ]


def list_selectable_flashcards(user_id: int) -> list[dict]:
    """Lista os flashcards do usuário com metadados de pasta para a tela de seleção."""
    rows = db.session.execute(
        select(Flashcard, Folder.name.label("folder_name"))
        .outerjoin(Folder, Flashcard.folder_id == Folder.id)
        .where(Flashcard.user_id == user_id)
        .order_by(func.lower(Flashcard.title).asc(), Flashcard.id.asc())
    ).all()

    return [
        {
            "id": card.id,
            "title": card.title,
            "front": card.front,
            "front_color": card.front_color,
            "front_dark": is_dark_color(card.front_color),
            "folder_id": card.folder_id,
            "folder_name": folder_name or DEFAULT_FOLDER_NAME,
        }
        for card, folder_name in rows
    ]


def _validate_and_resolve_card_ids(user_id: int, raw_card_ids) -> list[int]:
    """Valida quantidade (5 a 200 cards únicos) e confirma em uma consulta que todos pertencem ao usuário."""
    unique_ids = _parse_unique_card_ids(raw_card_ids)

    if len(unique_ids) < MIN_EXERCISE_CARDS:
        raise ExerciseError(
            f"Selecione pelo menos {MIN_EXERCISE_CARDS} cards para criar o exercício.",
            status_code=400,
            field="card_ids",
        )

    if len(unique_ids) > MAX_EXERCISE_CARDS:
        raise ExerciseError(
            f"Um exercício pode conter no máximo {MAX_EXERCISE_CARDS} cards.",
            status_code=400,
            field="card_ids",
        )

    # Confirma em uma única consulta que todos os IDs existem e pertencem ao usuário (evita IDOR).
    owned_ids = set(
        db.session.scalars(
            select(Flashcard.id).where(
                Flashcard.user_id == user_id,
                Flashcard.id.in_(unique_ids),
            )
        ).all()
    )
    if len(owned_ids) != len(unique_ids) or len(owned_ids) < MIN_EXERCISE_CARDS:
        raise ExerciseError(
            "Um ou mais cards selecionados são inválidos ou não pertencem à sua conta.",
            status_code=400,
            field="card_ids",
        )
    return unique_ids


def create_exercise(user_id: int, raw_card_ids, name) -> tuple[Exercise, int]:
    """Cria um exercício validando nome obrigatório único e 5 a 200 cards do usuário; retorna (exercise, total)."""
    clean_name = _validate_exercise_name(name)
    _ensure_unique_exercise_name(user_id, clean_name)
    unique_ids = _validate_and_resolve_card_ids(user_id, raw_card_ids)

    exercise = Exercise(user_id=user_id, name=clean_name)
    db.session.add(exercise)
    try:
        db.session.flush()
        for position, card_id in enumerate(unique_ids):
            db.session.add(
                ExerciseCard(
                    exercise_id=exercise.id,
                    flashcard_id=card_id,
                    position=position,
                )
            )
        db.session.commit()
    except IntegrityError as exc:
        # Trata condição de corrida caso dois exercícios com o mesmo nome sejam enviados juntos.
        db.session.rollback()
        raise ExerciseError(
            "Você já possui um exercício com esse nome.",
            status_code=409,
            field="name",
        ) from exc

    invalidate_exercise_cache(user_id)
    return exercise, len(unique_ids)


def get_exercise_card_ids(user_id: int, exercise_id: int) -> tuple[Exercise, set[int]]:
    """Retorna o exercício e o conjunto de IDs de flashcards vinculados (para preencher a tela de edição)."""
    exercise = get_user_exercise(user_id, exercise_id)
    card_ids = set(
        db.session.scalars(
            select(ExerciseCard.flashcard_id).where(ExerciseCard.exercise_id == exercise.id)
        ).all()
    )
    return exercise, card_ids


def update_exercise(user_id: int, exercise_id: int, raw_card_ids, name) -> tuple[Exercise, int]:
    """Atualiza nome e flashcards de um exercício validando unicidade, dono e quantidade; retorna (exercise, total)."""
    exercise = get_user_exercise(user_id, exercise_id)
    clean_name = _validate_exercise_name(name)
    _ensure_unique_exercise_name(user_id, clean_name, exclude_exercise_id=exercise.id)
    unique_ids = _validate_and_resolve_card_ids(user_id, raw_card_ids)

    exercise.name = clean_name
    try:
        # Remove os vínculos antigos antes de inserir a nova seleção na mesma transação atômica.
        db.session.execute(
            sa_delete(ExerciseCard).where(ExerciseCard.exercise_id == exercise.id)
        )
        db.session.flush()

        for position, card_id in enumerate(unique_ids):
            db.session.add(
                ExerciseCard(
                    exercise_id=exercise.id,
                    flashcard_id=card_id,
                    position=position,
                )
            )
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise ExerciseError(
            "Você já possui um exercício com esse nome.",
            status_code=409,
            field="name",
        ) from exc

    invalidate_exercise_cache(user_id)
    return exercise, len(unique_ids)


def delete_exercise(user_id: int, exercise_id: int) -> None:
    """Exclui o exercício do usuário (preservando os flashcards na biblioteca)."""
    exercise = get_user_exercise(user_id, exercise_id)
    db.session.delete(exercise)
    db.session.commit()
    invalidate_exercise_cache(user_id)


def get_exercise_playable_cards(user_id: int, exercise_id: int) -> tuple[Exercise, list[dict]]:
    """Retorna o exercício e seus flashcards serializados prontos para a rodada de memorização."""
    exercise = get_user_exercise(user_id, exercise_id)
    cards = list(
        db.session.scalars(
            select(Flashcard)
            .join(ExerciseCard, ExerciseCard.flashcard_id == Flashcard.id)
            .where(
                ExerciseCard.exercise_id == exercise.id,
                Flashcard.user_id == user_id,
            )
            .order_by(ExerciseCard.position.asc(), ExerciseCard.id.asc())
        ).all()
    )

    serialized = [
        {
            "id": card.id,
            "title": card.title,
            "front": card.front,
            "back": card.back,
            "frontColor": card.front_color,
            "backColor": card.back_color,
            "frontDark": is_dark_color(card.front_color),
            "backDark": is_dark_color(card.back_color),
            "bordered": card.has_border,
            "radius": card.border_radius,
        }
        for card in cards
    ]
    return exercise, serialized


def serialize_exercise(exercise: Exercise, card_count: int) -> dict:
    return {
        "id": exercise.id,
        "name": exercise.name,
        "card_count": card_count,
        "created_at": exercise.created_at.isoformat() if exercise.created_at else None,
    }
