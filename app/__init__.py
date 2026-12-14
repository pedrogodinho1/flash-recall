import os

from flask import Flask, flash, jsonify, redirect, request, url_for
from flask_login import current_user
from flask_wtf.csrf import CSRFError

from app.config import Config, DEFAULT_DEV_SECRET_KEY
from app.extensions import csrf, db, login_manager, migrate
from app.http_utils import wants_json

# CSP restrita: bloqueia scripts inline/externos não autorizados e impede clickjacking (frame-ancestors).
_CONTENT_SECURITY_POLICY = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
    "font-src 'self' https://fonts.gstatic.com; "
    "img-src 'self' data:; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "frame-ancestors 'none'; "
    "form-action 'self'"
)


def create_app(config_overrides: dict | None = None) -> Flask:
    # Application factory: cria instâncias isoladas do Flask, o que facilita
    # testes e configurações separadas sem depender de um objeto global.
    app = Flask(__name__)
    app.config.from_object(Config)

    if config_overrides:
        app.config.update(config_overrides)

    # Bloqueia inicialização em produção caso SECRET_KEY continue no valor padrão de desenvolvimento.
    is_production = os.environ.get("FLASK_ENV") == "production"
    if is_production and not app.config.get("TESTING"):
        secret = app.config.get("SECRET_KEY") or ""
        if secret == DEFAULT_DEV_SECRET_KEY or len(secret) < 32:
            raise RuntimeError(
                "Configure uma SECRET_KEY forte (mínimo 32 caracteres) no ambiente de produção."
            )

    # Garante que a pasta instance/ exista antes do SQLite abrir o arquivo do banco.
    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)
    # render_as_batch=True permite alterar colunas e constraints no SQLite via Alembic.
    migrate.init_app(app, db, render_as_batch=True)
    login_manager.init_app(app)
    csrf.init_app(app)

    # Importa os modelos para registrá-los nos metadados do SQLAlchemy/Alembic.
    from app import models  # noqa: F401

    # Imports locais evitam dependência circular caso outros módulos importem de `app`.
    from app.account import account_bp
    from app.auth import auth_bp
    from app.cards import cards_bp
    from app.folders import folders_bp
    from app.routes import main_bp
    from app.services.flashcard_service import is_dark_color
    from app.services.folder_service import MAX_FOLDER_NAME_LENGTH, list_user_folders

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(account_bp)
    app.register_blueprint(cards_bp)
    app.register_blueprint(folders_bp)

    # Filtro Jinja para ajustar automaticamente a cor da tinta em cards com fundo escuro.
    app.jinja_env.filters["is_dark_color"] = is_dark_color

    # Disponibiliza as pastas do usuário para o menu lateral em todas as páginas autenticadas.
    @app.context_processor
    def inject_sidebar_folders():
        if current_user.is_authenticated:
            return {
                "sidebar_folders": list_user_folders(current_user.id),
                "max_folder_name_length": MAX_FOLDER_NAME_LENGTH,
            }
        return {"sidebar_folders": [], "max_folder_name_length": MAX_FOLDER_NAME_LENGTH}

    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=()",
        )
        response.headers.setdefault("Content-Security-Policy", _CONTENT_SECURITY_POLICY)

        # Impede cache em navegador para páginas autenticadas e endpoints sensíveis de auth.
        if current_user.is_authenticated or request.path.startswith("/auth/"):
            response.headers["Cache-Control"] = "no-store, max-age=0"
            response.headers["Pragma"] = "no-cache"

        return response

    @app.errorhandler(CSRFError)
    def handle_csrf_error(_error):
        if wants_json():
            return jsonify({"error": "Token CSRF ausente ou inválido."}), 400
        flash("Sessão expirada ou formulário inválido. Tente novamente.", "error")
        return redirect(url_for("main.index") if current_user.is_authenticated else url_for("auth.login"))

    @app.errorhandler(413)
    def handle_payload_too_large(_error):
        if wants_json():
            return jsonify({"error": "Requisição excede o tamanho máximo permitido."}), 413
        flash("Os dados enviados excedem o tamanho máximo permitido.", "error")
        return redirect(url_for("main.index") if current_user.is_authenticated else url_for("auth.login"))

    return app
