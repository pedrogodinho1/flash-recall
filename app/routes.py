from flask import Blueprint, jsonify, render_template
from flask_login import current_user, login_required

from app.services.flashcard_service import list_user_flashcards

# Blueprint separa as rotas da inicialização do app e permite dividir novas
# áreas da aplicação em módulos próprios no futuro.
main_bp = Blueprint("main", __name__)


@main_bp.route("/")
@login_required
def index():
    flashcards = list_user_flashcards(current_user.id)
    return render_template("index.html", flashcards=flashcards)


@main_bp.route("/health")
def health():
    # Endpoint simples em JSON para checar se o servidor está de pé sem renderizar HTML.
    return jsonify({"status": "ok", "app": "Flash Recall"})
