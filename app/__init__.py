import os

from flask import Flask

from app.config import Config
from app.extensions import db, migrate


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

    # Importa os modelos para registrá-los nos metadados do SQLAlchemy/Alembic.
    from app import models  # noqa: F401

    # Import local evita dependência circular caso outros módulos importem de `app`.
    from app.routes import main_bp

    app.register_blueprint(main_bp)

    return app
