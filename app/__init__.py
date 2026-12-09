import os

from flask import Flask, flash, jsonify, redirect, request, url_for
from flask_login import current_user
from flask_wtf.csrf import CSRFError

from app.config import Config
from app.extensions import csrf, db, login_manager, migrate


def create_app(config_overrides: dict | None = None) -> Flask:
    # Application factory: cria instâncias isoladas do Flask, o que facilita
    # testes e configurações separadas sem depender de um objeto global.
    app = Flask(__name__)
    app.config.from_object(Config)

    if config_overrides:
        app.config.update(config_overrides)

    # Garante que a pasta instance/ exista antes do SQLite abrir o arquivo do banco.
    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)

    # Importa os modelos para registrá-los nos metadados do SQLAlchemy/Alembic.
    from app import models  # noqa: F401

    # Imports locais evitam dependência circular caso outros módulos importem de `app`.
    from app.auth import auth_bp
    from app.cards import cards_bp
    from app.routes import main_bp
    from app.services.flashcard_service import is_dark_color

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(cards_bp)

    # Filtro Jinja para ajustar automaticamente a cor da tinta em cards com fundo escuro.
    app.jinja_env.filters["is_dark_color"] = is_dark_color

    # Garante resposta consistente quando um formulário ou requisição chegar sem token CSRF válido.
    @app.errorhandler(CSRFError)
    def handle_csrf_error(_error):
        wants_json = (
            request.is_json
            or request.accept_mimetypes.best == "application/json"
        )
        if wants_json:
            return jsonify({"error": "Token CSRF ausente ou inválido."}), 400
        flash("Sessão expirada ou formulário inválido. Tente novamente.", "error")
        return redirect(url_for("main.index") if current_user.is_authenticated else url_for("auth.login"))

    return app
