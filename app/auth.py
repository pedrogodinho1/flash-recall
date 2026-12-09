from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from flask_wtf.csrf import generate_csrf

from app.services.auth_service import (
    MAX_NAME_LENGTH,
    AuthError,
    authenticate_user,
    is_safe_redirect_url,
    register_user,
    serialize_user,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


def _wants_json() -> bool:
    return (
        request.is_json
        or request.accept_mimetypes.best == "application/json"
    )


def _get_payload() -> dict:
    """Aceita tanto formulários HTML quanto corpo JSON no mesmo endpoint."""
    if request.is_json:
        data = request.get_json(silent=True)
        return data if isinstance(data, dict) else {}
    return request.form.to_dict()


def _parse_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "on", "yes"}
    return bool(value)


@auth_bp.get("/csrf-token")
def csrf_token():
    # Permite que clientes JS/fetch ou testes obtenham um token CSRF válido mantendo a proteção ativa.
    return jsonify({"csrf_token": generate_csrf()}), 200


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        if _wants_json():
            return jsonify({"user": serialize_user(current_user)}), 200
        return redirect(url_for("main.index"))

    if request.method == "GET":
        if _wants_json():
            return jsonify({"endpoint": "register", "fields": ["name", "email", "password", "password_confirm"]}), 200
        return render_template("auth/register.html", form_data={}, max_name_length=MAX_NAME_LENGTH)

    payload = _get_payload()
    password_confirm = payload.get("password_confirm") if "password_confirm" in payload else None

    try:
        user = register_user(
            name=payload.get("name", ""),
            email=payload.get("email", ""),
            password=payload.get("password", ""),
            password_confirm=password_confirm,
        )
    except AuthError as err:
        if _wants_json():
            return jsonify({"error": err.message, "field": err.field}), err.status_code
        # Re-renderiza mantendo nome e e-mail (nunca as senhas) para evitar redigitação.
        return (
            render_template(
                "auth/register.html",
                error=err.message,
                error_field=err.field,
                max_name_length=MAX_NAME_LENGTH,
                form_data={
                    "name": payload.get("name", ""),
                    "email": payload.get("email", ""),
                },
            ),
            err.status_code,
        )

    login_user(user)
    if _wants_json():
        return jsonify({"user": serialize_user(user)}), 201

    flash("Conta criada com sucesso.", "success")
    return redirect(url_for("main.index"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        if _wants_json():
            return jsonify({"user": serialize_user(current_user)}), 200
        return redirect(url_for("main.index"))

    if request.method == "GET":
        if _wants_json():
            return jsonify({"endpoint": "login", "fields": ["email", "password", "remember"]}), 200
        raw_next = request.args.get("next")
        safe_next = raw_next if is_safe_redirect_url(raw_next, request.host_url) else None
        return render_template("auth/login.html", form_data={}, next_url=safe_next)

    payload = _get_payload()
    next_url = payload.get("next") or request.args.get("next")
    safe_next = next_url if is_safe_redirect_url(next_url, request.host_url) else None
    remember = _parse_bool(payload.get("remember", False))

    try:
        user = authenticate_user(
            email=payload.get("email", ""),
            password=payload.get("password", ""),
        )
    except AuthError as err:
        if _wants_json():
            return jsonify({"error": err.message, "field": err.field}), err.status_code
        return (
            render_template(
                "auth/login.html",
                error=err.message,
                error_field=err.field,
                next_url=safe_next,
                form_data={
                    "email": payload.get("email", ""),
                    "remember": remember,
                },
            ),
            err.status_code,
        )

    login_user(user, remember=remember)
    destination = safe_next or url_for("main.index")

    if _wants_json():
        return jsonify({"user": serialize_user(user), "next": destination}), 200

    flash("Login realizado com sucesso.", "success")
    return redirect(destination)


@auth_bp.post("/logout")
@login_required
def logout():
    # Logout via POST evita encerramento forçado de sessão por links/imagens externas (CSRF).
    logout_user()
    if _wants_json():
        return jsonify({"status": "ok"}), 200

    flash("Você saiu da sua conta.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.get("/me")
@login_required
def me():
    return jsonify({"user": serialize_user(current_user)}), 200
