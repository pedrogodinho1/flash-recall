from flask import Blueprint, jsonify, render_template, request
from flask_login import current_user, login_required

from app.services.flashcard_service import CARDS_PER_PAGE, VALID_SORT_ORDERS, paginate_user_flashcards

# Blueprint separa as rotas da inicialização do app e permite dividir novas
# áreas da aplicação em módulos próprios no futuro.
main_bp = Blueprint("main", __name__)


@main_bp.route("/")
@login_required
def index():
    page = request.args.get("page", 1, type=int) or 1
    search_query = (request.args.get("q") or "").strip()
    raw_sort = (request.args.get("sort") or "recent").strip().lower()
    sort_order = raw_sort if raw_sort in VALID_SORT_ORDERS else "recent"

    pagination = paginate_user_flashcards(
        user_id=current_user.id,
        page=page,
        per_page=CARDS_PER_PAGE,
        search=search_query,
        sort=sort_order,
    )
    return render_template(
        "index.html",
        flashcards=pagination.items,
        pagination=pagination,
        search_query=search_query,
        sort_order=sort_order,
    )


@main_bp.route("/health")
def health():
    # Endpoint simples em JSON para checar se o servidor está de pé sem renderizar HTML.
    return jsonify({"status": "ok", "app": "Flash Recall"})
