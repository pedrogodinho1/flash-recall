from flask import Blueprint, jsonify, render_template
from flask_login import login_required

# Blueprint separa as rotas da inicialização do app e permite dividir novas
# áreas da aplicação em módulos próprios no futuro.
main_bp = Blueprint("main", __name__)


@main_bp.route("/")
@login_required
def index():
    return render_template("index.html")


@main_bp.route("/health")
def health():
    # Endpoint simples em JSON para checar se o servidor está de pé sem renderizar HTML.
    return jsonify({"status": "ok", "app": "Flash Recall"})
