import hmac

from flask import flash, jsonify, redirect, request, session, url_for
from flask_login import LoginManager, logout_user
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import event
from sqlalchemy.engine import Engine

from app.http_utils import wants_json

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


def clear_authenticated_session() -> None:
    """Limpa a sessão antes de logout_user() para preservar session['_remember'] = 'clear'."""
    session.clear()
    logout_user()


@login_manager.user_loader
def _load_user(user_id: str):
    """Carrega o usuário validando também o token vinculado ao hash atual da senha."""
    from app.models import User

    if not isinstance(user_id, str):
        return None
    raw_id, sep, token = user_id.partition(":")
    if not sep or not token:
        return None

    try:
        parsed_id = int(raw_id)
    except (TypeError, ValueError):
        return None

    user = db.session.get(User, parsed_id)
    if user is None or not hmac.compare_digest(user.session_token(), token):
        return None
    return user


@login_manager.unauthorized_handler
def _handle_unauthorized():
    # Clientes JSON (fetch/API) recebem 401 em vez de redirecionamento HTML para o login.
    if wants_json():
        return jsonify({"error": "Autenticação obrigatória."}), 401

    next_path = request.full_path.rstrip("?")
    # Ao acessar a raiz "/" sem login, redireciona direto sem banner redundante nem ?next=/.
    if next_path == "/":
        return redirect(url_for("auth.login"))

    flash(login_manager.login_message, login_manager.login_message_category)
    return redirect(url_for("auth.login", next=next_path))


# Configura integridade e concorrência em toda conexão SQLite aberta pelo SQLAlchemy:
# - foreign_keys=ON garante CASCADE/SET NULL;
# - busy_timeout=5000 e journal_mode=WAL reduzem erros de lock sob acessos simultâneos.
@event.listens_for(Engine, "connect")
def _configure_sqlite_connection(dbapi_connection, _connection_record):
    if dbapi_connection.__class__.__module__.startswith("sqlite3"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
        db_name = cursor.execute("PRAGMA database_list").fetchone()
        if db_name and db_name[2]:
            cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()
