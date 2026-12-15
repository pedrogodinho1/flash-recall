from flask import g, has_request_context
from sqlalchemy import delete as sa_delete, func, select, update
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.http_utils import as_str, has_control_chars
from app.models import Flashcard, Folder

DEFAULT_FOLDER_NAME = "Principal"
MAX_FOLDER_NAME_LENGTH = 60


def invalidate_folder_cache(user_id: int | None = None) -> None:
    """Limpa o cache de pastas da requisição HTTP atual após qualquer mutação em pastas ou cards."""
    if not has_request_context():
        return
    if user_id is None:
        g.pop("_folder_list_cache", None)
        g.pop("_default_folder_cache", None)
        return
    folder_cache = g.get("_folder_list_cache")
    if isinstance(folder_cache, dict):
        folder_cache.pop(user_id, None)
    default_cache = g.get("_default_folder_cache")
    if isinstance(default_cache, dict):
        default_cache.pop(user_id, None)


class FolderError(Exception):
    """Erro de domínio para validação ou permissão em operações de pastas."""

    def __init__(self, message: str, status_code: int = 400, field: str | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.field = field


def is_default_folder(folder: Folder) -> bool:
    return folder.parent_id is None and folder.name.lower() == DEFAULT_FOLDER_NAME.lower()


def _ensure_not_default(folder: Folder) -> None:
    if is_default_folder(folder):
        raise FolderError(
            "A pasta Principal não pode ser alterada, movida ou excluída.",
            status_code=403,
        )


def _ensure_unique_folder_name(
    user_id: int,
    clean_name: str,
    parent_id: int | None,
    exclude_folder_id: int | None = None,
) -> None:
    """Impede pastas duplicadas no mesmo nível (case-insensitive com suporte a acentos)."""
    target = clean_name.casefold()
    query = select(Folder.id, Folder.name).where(Folder.user_id == user_id)
    if parent_id is None:
        query = query.where(Folder.parent_id.is_(None))
    else:
        query = query.where(Folder.parent_id == parent_id)

    if exclude_folder_id is not None:
        query = query.where(Folder.id != exclude_folder_id)

    for _folder_id, existing_name in db.session.execute(query).all():
        if (existing_name or "").strip().casefold() == target:
            raise FolderError("Já existe uma pasta com esse nome nesse nível.", status_code=409, field="name")


def ensure_default_folder(user_id: int) -> Folder:
    """Garante que o usuário tenha a pasta padrão 'Principal' e vincula cards sem pasta a ela."""
    if has_request_context():
        default_cache = g.get("_default_folder_cache")
        if isinstance(default_cache, dict) and user_id in default_cache:
            cached = default_cache[user_id]
            if cached in db.session:
                return cached

    folder = db.session.scalar(
        select(Folder).where(
            Folder.user_id == user_id,
            Folder.parent_id.is_(None),
            func.lower(Folder.name) == DEFAULT_FOLDER_NAME.lower(),
        )
    )
    dirty = False
    if folder is None:
        folder = Folder(user_id=user_id, name=DEFAULT_FOLDER_NAME, parent_id=None)
        db.session.add(folder)
        try:
            db.session.flush()
            dirty = True
        except IntegrityError:
            db.session.rollback()
            folder = db.session.scalar(
                select(Folder).where(
                    Folder.user_id == user_id,
                    Folder.parent_id.is_(None),
                    func.lower(Folder.name) == DEFAULT_FOLDER_NAME.lower(),
                )
            )

    # Migra cards antigos sem pasta (folder_id=NULL) via UPDATE direto sem carregar linhas em memória.
    result = db.session.execute(
        update(Flashcard)
        .where(Flashcard.user_id == user_id, Flashcard.folder_id.is_(None))
        .values(folder_id=folder.id)
    )
    if result.rowcount:
        dirty = True

    if dirty:
        db.session.commit()

    if has_request_context():
        default_cache = g.setdefault("_default_folder_cache", {})
        default_cache[user_id] = folder

    return folder


def get_user_folder(user_id: int, folder_id: int) -> Folder:
    """Busca a pasta garantindo que pertence ao usuário autenticado (evita IDOR)."""
    folder = db.session.scalar(
        select(Folder).where(Folder.id == folder_id, Folder.user_id == user_id)
    )
    if folder is None:
        raise FolderError("Pasta não encontrada.", status_code=404, field="folder_id")
    return folder


def _validate_folder_name(name) -> str:
    clean_name = as_str(name).strip()
    if not clean_name or len(clean_name) > MAX_FOLDER_NAME_LENGTH or has_control_chars(clean_name):
        raise FolderError(
            f"O nome da pasta deve ter entre 1 e {MAX_FOLDER_NAME_LENGTH} caracteres válidos.",
            status_code=400,
            field="name",
        )
    return clean_name


def create_folder(
    user_id: int,
    name,
    parent_id: int | None = None,
) -> Folder:
    clean_name = _validate_folder_name(name)

    if parent_id is not None:
        get_user_folder(user_id, parent_id)

    _ensure_unique_folder_name(user_id, clean_name, parent_id)

    folder = Folder(user_id=user_id, name=clean_name, parent_id=parent_id)
    db.session.add(folder)
    try:
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise FolderError("Já existe uma pasta com esse nome nesse nível.", status_code=409, field="name") from exc
    invalidate_folder_cache(user_id)
    return folder


def rename_folder(user_id: int, folder_id: int, new_name) -> Folder:
    folder = get_user_folder(user_id, folder_id)
    _ensure_not_default(folder)

    clean_name = _validate_folder_name(new_name)

    _ensure_unique_folder_name(user_id, clean_name, folder.parent_id, exclude_folder_id=folder.id)

    folder.name = clean_name
    try:
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise FolderError("Já existe uma pasta com esse nome nesse nível.", status_code=409, field="name") from exc
    invalidate_folder_cache(user_id)
    return folder


def _collect_subtree_ids(user_id: int, root_id: int) -> set[int]:
    """Retorna o ID da pasta junto com todos os IDs de suas subpastas descendentes."""
    rows = db.session.execute(
        select(Folder.id, Folder.parent_id).where(Folder.user_id == user_id)
    ).all()
    children_map: dict[int | None, list[int]] = {}
    for fid, pid in rows:
        children_map.setdefault(pid, []).append(fid)

    visited: set[int] = set()
    stack = [root_id]
    while stack:
        current = stack.pop()
        if current in visited:
            continue
        visited.add(current)
        stack.extend(children_map.get(current, []))
    return visited


def move_folder(user_id: int, folder_id: int, target_parent_id: int | None) -> Folder:
    """Move a pasta para dentro de outra (subpasta) ou para a raiz (pasta independente)."""
    folder = get_user_folder(user_id, folder_id)
    _ensure_not_default(folder)

    if target_parent_id is not None:
        if target_parent_id == folder.id:
            raise FolderError("Uma pasta não pode ser subpasta dela mesma.", status_code=400, field="parent_id")

        target = get_user_folder(user_id, target_parent_id)
        # Impede ciclos na hierarquia (ex.: mover pai para dentro de um filho/neto).
        subtree_ids = _collect_subtree_ids(user_id, folder.id)
        if target.id in subtree_ids:
            raise FolderError(
                "Não é possível mover uma pasta para dentro de uma de suas subpastas.",
                status_code=400,
                field="parent_id",
            )

    _ensure_unique_folder_name(
        user_id,
        folder.name,
        target_parent_id,
        exclude_folder_id=folder.id,
    )

    folder.parent_id = target_parent_id
    try:
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise FolderError("Já existe uma pasta com esse nome nesse nível.", status_code=409, field="parent_id") from exc
    invalidate_folder_cache(user_id)
    return folder


VALID_DELETE_CARD_ACTIONS = {"move", "delete"}


def delete_folder(
    user_id: int,
    folder_id: int,
    card_action: str = "move",
    target_folder_id: int | None = None,
) -> dict:
    """Exclui a pasta (e subpastas), movendo ou excluindo os flashcards conforme escolha do usuário."""
    folder = get_user_folder(user_id, folder_id)
    _ensure_not_default(folder)

    clean_action = as_str(card_action).strip().lower() or "move"
    if clean_action not in VALID_DELETE_CARD_ACTIONS:
        raise FolderError("Ação inválida para os flashcards da pasta.", status_code=400, field="card_action")

    subtree_ids = _collect_subtree_ids(user_id, folder.id)
    affected_cards = (
        db.session.scalar(
            select(func.count(Flashcard.id)).where(
                Flashcard.user_id == user_id,
                Flashcard.folder_id.in_(subtree_ids),
            )
        )
        or 0
    )

    destination_name: str | None = None
    if affected_cards > 0:
        if clean_action == "delete":
            db.session.execute(
                sa_delete(Flashcard).where(
                    Flashcard.user_id == user_id,
                    Flashcard.folder_id.in_(subtree_ids),
                )
            )
        else:
            if target_folder_id is None:
                target_folder = ensure_default_folder(user_id)
            else:
                target_folder = get_user_folder(user_id, target_folder_id)
                if target_folder.id in subtree_ids:
                    raise FolderError(
                        "Escolha uma pasta de destino fora da pasta que está sendo excluída.",
                        status_code=400,
                        field="target_folder_id",
                    )
            destination_name = target_folder.name
            db.session.execute(
                update(Flashcard)
                .where(Flashcard.user_id == user_id, Flashcard.folder_id.in_(subtree_ids))
                .values(folder_id=target_folder.id)
            )

    db.session.delete(folder)
    db.session.commit()
    invalidate_folder_cache(user_id)
    return {
        "affected_cards": affected_cards,
        "card_action": clean_action,
        "destination_name": destination_name,
    }


def list_user_folders(user_id: int) -> list[dict]:
    """Lista todas as pastas do usuário com contagem de cards, mantendo 'Principal' no topo."""
    if has_request_context():
        folder_cache = g.get("_folder_list_cache")
        if isinstance(folder_cache, dict) and user_id in folder_cache:
            return folder_cache[user_id]

    default_folder = ensure_default_folder(user_id)

    folders = list(
        db.session.scalars(
            select(Folder)
            .where(Folder.user_id == user_id)
            .order_by(func.lower(Folder.name).asc(), Folder.id.asc())
        ).all()
    )

    counts_rows = db.session.execute(
        select(Flashcard.folder_id, func.count(Flashcard.id))
        .where(Flashcard.user_id == user_id)
        .group_by(Flashcard.folder_id)
    ).all()
    counts = {folder_id: count for folder_id, count in counts_rows}

    by_parent: dict[int | None, list[Folder]] = {}
    for folder in folders:
        by_parent.setdefault(folder.parent_id, []).append(folder)

    # Garante que 'Principal' apareça sempre como primeiro item na raiz.
    roots = by_parent.get(None, [])
    roots.sort(key=lambda f: (0 if f.id == default_folder.id else 1, f.name.lower(), f.id))

    # Calcula total de cards na subárvore (pasta + subpastas) com proteção contra ciclos.
    subtree_totals: dict[int, int] = {}

    def compute_subtree_total(fid: int, visiting: set[int]) -> int:
        if fid in subtree_totals:
            return subtree_totals[fid]
        if fid in visiting:
            return 0
        visiting.add(fid)
        total = counts.get(fid, 0)
        for child in by_parent.get(fid, []):
            total += compute_subtree_total(child.id, visiting)
        visiting.discard(fid)
        subtree_totals[fid] = total
        return total

    ordered: list[dict] = []
    seen_ids: set[int] = set()

    def walk(parent_id: int | None, depth: int) -> None:
        children = roots if parent_id is None else by_parent.get(parent_id, [])
        for item in children:
            if item.id in seen_ids:
                continue
            seen_ids.add(item.id)
            ordered.append(
                {
                    "id": item.id,
                    "name": item.name,
                    "parent_id": item.parent_id,
                    "depth": depth,
                    "card_count": counts.get(item.id, 0),
                    "subtree_card_count": compute_subtree_total(item.id, set()),
                    "is_default": item.id == default_folder.id,
                }
            )
            walk(item.id, depth + 1)

    walk(None, 0)

    if has_request_context():
        folder_cache = g.setdefault("_folder_list_cache", {})
        folder_cache[user_id] = ordered

    return ordered


def serialize_folder(folder: Folder) -> dict:
    return {
        "id": folder.id,
        "name": folder.name,
        "parent_id": folder.parent_id,
        "is_default": is_default_folder(folder),
    }
