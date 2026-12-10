from flask import Blueprint, current_app, flash, jsonify, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user
from flask_wtf.csrf import generate_csrf

from app.http_utils import as_str, get_payload, parse_bool, wants_json
from app.services.auth_service import (
    MAX_NAME_LENGTH,
    AuthError,
    authenticate_user,
    is_safe_redirect_url,
    normalize_email,
    register_user,
    serialize_user,
)
from app.services.rate_limiter import auth_limiter

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")

# Limites contra força bruta em login e abuso de cadastro.
_LOGIN_WINDOW_SECONDS = 300
_LOGIN_MAX_PER_ACCOUNT = 10
_LOGIN_MAX_PER_IP = 30
_REGISTER_WINDOW_SECONDS = 900
_REGISTER_MAX_PER_IP = 15


def _client_ip() -> str:
    return request.remote_addr or "unknown"


def _rate_limit_enabled() -> bool:
    return bool(current_app.config.get("RATE_LIMIT_ENABLED", True))


@auth_bp.get("/csrf-token")
def csrf_token():
    # Permite que clientes JS/fetch ou testes obtenham um token CSRF válido mantendo a proteção ativa.
    return jsonify({"csrf_token": generate_csrf()}), 200


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        if wants_json():
            return jsonify({"user": serialize_user(current_user)}), 200
        return redirect(url_for("main.index"))

    if request.method == "GET":
        if wants_json():
            return jsonify({"endpoint": "register", "fields": ["name", "email", "password", "password_confirm"]}), 200
        return render_template("auth/register.html", form_data={}, max_name_length=MAX_NAME_LENGTH)

    payload = get_payload()
    safe_name = as_str(payload.get("name", ""))
    safe_email = as_str(payload.get("email", ""))

    ip_key = f"register:ip:{_client_ip()}"
    if _rate_limit_enabled() and auth_limiter.is_limited(
        ip_key, _REGISTER_MAX_PER_IP, _REGISTER_WINDOW_SECONDS
    ):
        message = "Muitas tentativas de cadastro. Aguarde alguns minutos e tente novamente."
        if wants_json():
            return jsonify({"error": message}), 429
        return (
            render_template(
                "auth/register.html",
                error=message,
                max_name_length=MAX_NAME_LENGTH,
                form_data={"name": safe_name, "email": safe_email},
            ),
            429,
        )

    password_confirm = payload.get("password_confirm") if "password_confirm" in payload else None

    try:
        user = register_user(
            name=payload.get("name", ""),
            email=payload.get("email", ""),
            password=payload.get("password", ""),
            password_confirm=password_confirm,
        )
    except AuthError as err:
        if _rate_limit_enabled():
            auth_limiter.record(ip_key, _REGISTER_WINDOW_SECONDS)
        if wants_json():
            return jsonify({"error": err.message, "field": err.field}), err.status_code
        # Re-renderiza mantendo nome e e-mail (nunca as senhas) para evitar redigitação.
        return (
            render_template(
                "auth/register.html",
                error=err.message,
                error_field=err.field,
                max_name_length=MAX_NAME_LENGTH,
                form_data={"name": safe_name, "email": safe_email},
            ),
            err.status_code,
        )

    if _rate_limit_enabled():
        auth_limiter.record(ip_key, _REGISTER_WINDOW_SECONDS)

    # Limpa qualquer estado anônimo anterior antes de iniciar sessão autenticada (anti-session fixation).
    session.clear()
    login_user(user)
    if wants_json():
        return jsonify({"user": serialize_user(user)}), 201

    flash("Conta criada com sucesso.", "success")
    return redirect(url_for("main.index"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        if wants_json():
            return jsonify({"user": serialize_user(current_user)}), 200
        return redirect(url_for("main.index"))

    if request.method == "GET":
        if wants_json():
            return jsonify({"endpoint": "login", "fields": ["email", "password", "remember"]}), 200
        raw_next = request.args.get("next")
        safe_next = raw_next if is_safe_redirect_url(raw_next, request.host_url) else None
        return render_template("auth/login.html", form_data={}, next_url=safe_next)

    payload = get_payload()
    safe_email = as_str(payload.get("email", ""))
    normalized_email = normalize_email(safe_email)
    next_url = payload.get("next") or request.args.get("next")
    safe_next = next_url if is_safe_redirect_url(next_url, request.host_url) else None
    remember = parse_bool(payload.get("remember"), default=False)

    ip = _client_ip()
    ip_key = f"login:ip:{ip}"
    account_key = f"login:acct:{ip}:{normalized_email}"

    if _rate_limit_enabled() and (
        auth_limiter.is_limited(ip_key, _LOGIN_MAX_PER_IP, _LOGIN_WINDOW_SECONDS)
        or (
            normalized_email
            and auth_limiter.is_limited(account_key, _LOGIN_MAX_PER_ACCOUNT, _LOGIN_WINDOW_SECONDS)
        )
    ):
        message = "Muitas tentativas de login. Aguarde alguns minutos e tente novamente."
        if wants_json():
            return jsonify({"error": message}), 429
        return (
            render_template(
                "auth/login.html",
                error=message,
                next_url=safe_next,
                form_data={"email": safe_email, "remember": remember},
            ),
            429,
        )

    try:
        user = authenticate_user(
            email=payload.get("email", ""),
            password=payload.get("password", ""),
        )
    except AuthError as err:
        if _rate_limit_enabled():
            auth_limiter.record(ip_key, _LOGIN_WINDOW_SECONDS)
            if normalized_email:
                auth_limiter.record(account_key, _LOGIN_WINDOW_SECONDS)
        if wants_json():
            return jsonify({"error": err.message, "field": err.field}), err.status_code
        return (
            render_template(
                "auth/login.html",
                error=err.message,
                error_field=err.field,
                next_url=safe_next,
                form_data={"email": safe_email, "remember": remember},
            ),
            err.status_code,
        )

    if _rate_limit_enabled() and normalized_email:
        auth_limiter.reset(account_key)

    session.clear()
    login_user(user, remember=remember)
    destination = safe_next or url_for("main.index")

    if wants_json():
        return jsonify({"user": serialize_user(user), "next": destination}), 200

    flash("Login realizado com sucesso.", "success")
    return redirect(destination)


@auth_bp.post("/logout")
@login_required
def logout():
    # Logout via POST + limpeza total da sessão evita CSRF de logout e resíduos em cookies.
    logout_user()
    session.clear()
    if wants_json():
        return jsonify({"status": "ok"}), 200

    flash("Você saiu da sua conta.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.get("/me")
@login_required
def me():
    return jsonify({"user": serialize_user(current_user)}), 200
