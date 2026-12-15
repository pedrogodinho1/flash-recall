from flask import Blueprint, flash, jsonify, redirect, render_template, request, session, url_for
from flask_login import current_user

from app.http_utils import parse_optional_int
from app.services.flashcard_service import (
    CARDS_PER_PAGE,
    VALID_SORT_ORDERS,
    is_dark_color,
    paginate_user_flashcards,
)
from app.services.folder_service import FolderError, ensure_default_folder, get_user_folder

# Blueprint separa as rotas da inicialização do app e permite dividir novas
# áreas da aplicação em módulos próprios no futuro.
main_bp = Blueprint("main", __name__)

_SORT_SESSION_KEY = "cards_sort_order"


@main_bp.route("/")
def index():
    # Visitantes não autenticados veem a página de apresentação com acesso a login/cadastro.
    if not current_user.is_authenticated:
        return render_template("about.html")

    ensure_default_folder(current_user.id)

    page = request.args.get("page", 1, type=int) or 1
    search_query = (request.args.get("q") or "").strip()

    raw_folder_id = request.args.get("folder")
    active_folder = None
    if raw_folder_id is not None and raw_folder_id != "":
        try:
            parsed_folder_id = parse_optional_int(raw_folder_id)
            if parsed_folder_id is not None:
                active_folder = get_user_folder(current_user.id, parsed_folder_id)
        except (TypeError, ValueError, FolderError):
            flash("Pasta não encontrada.", "error")
            return redirect(url_for("main.index"))

    # Persiste a ordenação escolhida na sessão para não perdê-la ao voltar de criar/editar/excluir.
    raw_sort = request.args.get("sort")
    if raw_sort is not None:
        candidate = raw_sort.strip().lower()
        sort_order = candidate if candidate in VALID_SORT_ORDERS else "recent"
        session[_SORT_SESSION_KEY] = sort_order
    else:
        saved_sort = session.get(_SORT_SESSION_KEY, "recent")
        sort_order = saved_sort if saved_sort in VALID_SORT_ORDERS else "recent"

    pagination = paginate_user_flashcards(
        user_id=current_user.id,
        page=page,
        per_page=CARDS_PER_PAGE,
        search=search_query,
        sort=sort_order,
        folder_id=active_folder.id if active_folder else None,
    )

    # Serializa os dados de pré-visualização uma única vez para o modal (evita duplicar atributos no HTML).
    cards_preview_data = {
        str(card.id): {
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
        for card in pagination.items
    }

    return render_template(
        "index.html",
        flashcards=pagination.items,
        cards_preview_data=cards_preview_data,
        pagination=pagination,
        search_query=search_query,
        sort_order=sort_order,
        active_folder=active_folder,
    )


@main_bp.route("/sobre")
def about():
    # Rota direta para a página de apresentação (acessível logado ou deslogado).
    return render_template("about.html")


@main_bp.route("/health")
def health():
    # Endpoint simples em JSON para checar se o servidor está de pé sem renderizar HTML.
    return jsonify({"status": "ok", "app": "Flash Recall"})
