from flask import flash, jsonify, redirect, request, url_for
from flask_login import LoginManager
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import event
from sqlalchemy.engine import Engine

# Instâncias sem app vinculado evitam imports circulares entre fábrica, modelos e rotas.
db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()
csrf = CSRFProtect()

login_manager.login_view = "auth.login"
login_manager.login_message = "Faça login para acessar esta página."
login_manager.login_message_category = "info"
# `strong` invalida a sessão se IP ou User-Agent mudarem de forma inesperada.
login_manager.session_protection = "strong"


@login_manager.user_loader
def _load_user(user_id: str):
    from app.models import User

    try:
        parsed_id = int(user_id)
    except (TypeError, ValueError):
        return None
    return db.session.get(User, parsed_id)


@login_manager.unauthorized_handler
def _handle_unauthorized():
    # Clientes JSON (fetch/API) recebem 401 em vez de redirecionamento HTML para o login.
    wants_json = (
        request.is_json
        or request.accept_mimetypes.best == "application/json"
    )
    if wants_json:
        return jsonify({"error": "Autenticação obrigatória."}), 401

    next_path = request.full_path.rstrip("?")
    # Ao acessar a raiz "/" sem login, redireciona direto sem banner redundante nem ?next=/.
    if next_path == "/":
        return redirect(url_for("auth.login"))

    flash(login_manager.login_message, login_manager.login_message_category)
    return redirect(url_for("auth.login", next=next_path))


# O SQLite ignora chaves estrangeiras (e ON DELETE CASCADE/SET NULL) por padrão;
# este listener ativa PRAGMA foreign_keys em toda conexão SQLite aberta pelo SQLAlchemy.
@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record):
    if dbapi_connection.__class__.__module__.startswith("sqlite3"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
