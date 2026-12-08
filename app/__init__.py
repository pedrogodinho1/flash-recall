from flask import Flask


def create_app() -> Flask:
    # Application factory: cria instâncias isoladas do Flask, o que facilita
    # testes e configurações separadas sem depender de um objeto global.
    app = Flask(__name__)

    # Import local evita dependência circular caso outros módulos importem de `app`.
    from app.routes import main_bp

    app.register_blueprint(main_bp)

    return app
