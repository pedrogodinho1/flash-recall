import time

from flask import Blueprint, flash, jsonify, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.http_utils import as_str, get_payload, is_rate_limit_enabled, wants_json
from app.services.auth_service import (
    MAX_EMAIL_LENGTH,
    MAX_NAME_LENGTH,
    MAX_PASSWORD_LENGTH,
    MIN_NAME_LENGTH,
    MIN_PASSWORD_LENGTH,
    AuthError,
    delete_user_account,
    is_email_available,
    is_username_available,
    normalize_email,
    serialize_user,
    update_email,
    update_password,
    update_username,
    validate_email,
    validate_username,
    verify_user_password,
)
from app.services.folder_service import invalidate_folder_cache
from app.services.rate_limiter import auth_limiter

account_bp = Blueprint("account", __name__, url_prefix="/account")

# Autorização temporária em sessão para a troca de senha em duas etapas (uso único, expira em 5 min).
_PASSWORD_VERIFIED_SESSION_KEY = "account_password_verified"
_PASSWORD_VERIFY_TTL_SECONDS = 300
_PASSWORD_VERIFY_WINDOW_SECONDS = 300
_PASSWORD_VERIFY_MAX_ATTEMPTS = 10
_AVAILABILITY_WINDOW_SECONDS = 60
_AVAILABILITY_MAX_REQUESTS = 60


def _has_valid_password_verification(user_id: int) -> bool:
    stamp = session.get(_PASSWORD_VERIFIED_SESSION_KEY)
    if not isinstance(stamp, dict):
        return False
    if stamp.get("user_id") != user_id:
        return False
    expires_at = stamp.get("expires_at")
    if not isinstance(expires_at, (int, float)) or time.time() > expires_at:
        session.pop(_PASSWORD_VERIFIED_SESSION_KEY, None)
        return False
    return True


def _account_context(
    *,
    username_value: str | None = None,
    username_error: str | None = None,
    editing_username: bool = False,
    email_value: str | None = None,
    email_error: str | None = None,
    editing_email: bool = False,
    editing_password: bool = False,
    password_step: str = "verify",
    password_error: str | None = None,
    password_error_field: str | None = None,
    deleting_account: bool = False,
    delete_account_error: str | None = None,
) -> dict:
    return {
        "min_name_length": MIN_NAME_LENGTH,
        "max_name_length": MAX_NAME_LENGTH,
        "max_email_length": MAX_EMAIL_LENGTH,
        "min_password_length": MIN_PASSWORD_LENGTH,
        "max_password_length": MAX_PASSWORD_LENGTH,
        "username_value": current_user.name if username_value is None else username_value,
        "username_error": username_error,
        "editing_username": editing_username,
        "email_value": current_user.email if email_value is None else email_value,
        "email_error": email_error,
        "editing_email": editing_email,
        "editing_password": editing_password,
        "password_step": password_step,
        "password_error": password_error,
        "password_error_field": password_error_field,
        "deleting_account": deleting_account,
        "delete_account_error": delete_account_error,
    }


@account_bp.get("/")
@login_required
def index():
    return render_template("account/index.html", **_account_context())


@account_bp.post("/username")
@login_required
def change_username():
    payload = get_payload()
    raw_name = as_str(payload.get("name", ""))

    try:
        user, changed = update_username(current_user, raw_name)
    except AuthError as err:
        if wants_json():
            return jsonify({"error": err.message, "field": err.field}), err.status_code
        return (
            render_template(
                "account/index.html",
                **_account_context(
                    username_value=raw_name,
                    username_error=err.message,
                    editing_username=True,
                ),
            ),
            err.status_code,
        )

    if wants_json():
        return jsonify({"user": serialize_user(user), "changed": changed}), 200

    if changed:
        flash("Nome de usuário atualizado com sucesso.", "success")
    else:
        flash("Seu nome de usuário permanece o mesmo.", "info")
    return redirect(f"{url_for('account.index')}#perfil")


@account_bp.get("/username/availability")
@login_required
def username_availability():
    rate_key = f"avail:username:user:{current_user.id}"
    if is_rate_limit_enabled() and auth_limiter.is_limited(
        rate_key, _AVAILABILITY_MAX_REQUESTS, _AVAILABILITY_WINDOW_SECONDS
    ):
        return jsonify({"error": "Muitas verificações em sequência. Aguarde um momento."}), 429
    if is_rate_limit_enabled():
        auth_limiter.record(rate_key, _AVAILABILITY_WINDOW_SECONDS)

    raw_name = request.args.get("name", "")
    try:
        clean_name = validate_username(raw_name)
    except AuthError as err:
        return jsonify(
            {
                "valid": False,
                "available": False,
                "same": False,
                "message": err.message,
            }
        ), 200

    if clean_name == current_user.name:
        return jsonify(
            {
                "valid": True,
                "available": True,
                "same": True,
                "message": "Este já é o seu nome de usuário atual.",
            }
        ), 200

    available = is_username_available(clean_name, exclude_user_id=current_user.id)
    if available:
        return jsonify(
            {
                "valid": True,
                "available": True,
                "same": False,
                "message": "Nome de usuário disponível.",
            }
        ), 200

    return jsonify(
        {
            "valid": True,
            "available": False,
            "same": False,
            "message": "Este nome de usuário já está em uso.",
        }
    ), 200


@account_bp.post("/email")
@login_required
def change_email():
    payload = get_payload()
    raw_email = as_str(payload.get("email", ""))

    try:
        user, changed = update_email(current_user, raw_email)
    except AuthError as err:
        if wants_json():
            return jsonify({"error": err.message, "field": err.field}), err.status_code
        return (
            render_template(
                "account/index.html",
                **_account_context(
                    email_value=raw_email,
                    email_error=err.message,
                    editing_email=True,
                ),
            ),
            err.status_code,
        )

    if wants_json():
        return jsonify({"user": serialize_user(user), "changed": changed}), 200

    if changed:
        flash("E-mail atualizado com sucesso.", "success")
    else:
        flash("Seu e-mail permanece o mesmo.", "info")
    return redirect(f"{url_for('account.index')}#informacoes")


@account_bp.get("/email/availability")
@login_required
def email_availability():
    rate_key = f"avail:email:user:{current_user.id}"
    if is_rate_limit_enabled() and auth_limiter.is_limited(
        rate_key, _AVAILABILITY_MAX_REQUESTS, _AVAILABILITY_WINDOW_SECONDS
    ):
        return jsonify({"error": "Muitas verificações em sequência. Aguarde um momento."}), 429
    if is_rate_limit_enabled():
        auth_limiter.record(rate_key, _AVAILABILITY_WINDOW_SECONDS)

    raw_email = request.args.get("email", "")
    try:
        normalized_email = validate_email(raw_email)
    except AuthError as err:
        return jsonify(
            {
                "valid": False,
                "available": False,
                "same": False,
                "message": err.message,
            }
        ), 200

    if normalized_email == normalize_email(current_user.email):
        return jsonify(
            {
                "valid": True,
                "available": True,
                "same": True,
                "message": "Este já é o e-mail atual da sua conta.",
            }
        ), 200

    available = is_email_available(normalized_email, exclude_user_id=current_user.id)
    if available:
        return jsonify(
            {
                "valid": True,
                "available": True,
                "same": False,
                "message": "E-mail disponível.",
            }
        ), 200

    return jsonify(
        {
            "valid": True,
            "available": False,
            "same": False,
            "message": "Este e-mail já está vinculado a outra conta.",
        }
    ), 200


@account_bp.post("/password/verify")
@login_required
def verify_password():
    rate_key = f"password_verify:user:{current_user.id}"
    if is_rate_limit_enabled() and auth_limiter.is_limited(
        rate_key, _PASSWORD_VERIFY_MAX_ATTEMPTS, _PASSWORD_VERIFY_WINDOW_SECONDS
    ):
        message = "Muitas tentativas incorretas. Aguarde alguns minutos e tente novamente."
        if wants_json():
            return jsonify({"verified": False, "error": message}), 429
        return (
            render_template(
                "account/index.html",
                **_account_context(
                    editing_password=True,
                    password_step="verify",
                    password_error=message,
                    password_error_field="current_password",
                ),
            ),
            429,
        )

    payload = get_payload()
    try:
        verify_user_password(current_user, payload.get("current_password", ""))
    except AuthError as err:
        session.pop(_PASSWORD_VERIFIED_SESSION_KEY, None)
        if is_rate_limit_enabled():
            auth_limiter.record(rate_key, _PASSWORD_VERIFY_WINDOW_SECONDS)
        if wants_json():
            return jsonify({"verified": False, "error": err.message, "field": err.field}), err.status_code
        return (
            render_template(
                "account/index.html",
                **_account_context(
                    editing_password=True,
                    password_step="verify",
                    password_error=err.message,
                    password_error_field=err.field,
                ),
            ),
            err.status_code,
        )

    if is_rate_limit_enabled():
        auth_limiter.reset(rate_key)

    session[_PASSWORD_VERIFIED_SESSION_KEY] = {
        "user_id": current_user.id,
        "expires_at": int(time.time()) + _PASSWORD_VERIFY_TTL_SECONDS,
    }

    if wants_json():
        return jsonify({"verified": True}), 200

    return render_template(
        "account/index.html",
        **_account_context(editing_password=True, password_step="update"),
    )


@account_bp.post("/password")
@login_required
def change_password():
    payload = get_payload()
    verified = _has_valid_password_verification(current_user.id)

    if not verified and "current_password" in payload:
        # Aplica o mesmo limite de tentativas da etapa 1 para evitar bypass via POST direto.
        rate_key = f"password_verify:user:{current_user.id}"
        if is_rate_limit_enabled() and auth_limiter.is_limited(
            rate_key, _PASSWORD_VERIFY_MAX_ATTEMPTS, _PASSWORD_VERIFY_WINDOW_SECONDS
        ):
            message = "Muitas tentativas incorretas. Aguarde alguns minutos e tente novamente."
            if wants_json():
                return jsonify({"error": message, "field": "current_password"}), 429
            return (
                render_template(
                    "account/index.html",
                    **_account_context(
                        editing_password=True,
                        password_step="verify",
                        password_error=message,
                        password_error_field="current_password",
                    ),
                ),
                429,
            )

        try:
            verify_user_password(current_user, payload.get("current_password", ""))
            verified = True
            if is_rate_limit_enabled():
                auth_limiter.reset(rate_key)
        except AuthError as err:
            if is_rate_limit_enabled():
                auth_limiter.record(rate_key, _PASSWORD_VERIFY_WINDOW_SECONDS)
            if wants_json():
                return jsonify({"error": err.message, "field": err.field}), err.status_code
            return (
                render_template(
                    "account/index.html",
                    **_account_context(
                        editing_password=True,
                        password_step="verify",
                        password_error=err.message,
                        password_error_field=err.field,
                    ),
                ),
                err.status_code,
            )

    if not verified:
        message = "Confirme sua senha atual antes de definir uma nova senha."
        if wants_json():
            return jsonify({"error": message, "field": "current_password"}), 403
        return (
            render_template(
                "account/index.html",
                **_account_context(
                    editing_password=True,
                    password_step="verify",
                    password_error=message,
                    password_error_field="current_password",
                ),
            ),
            403,
        )

    user = current_user._get_current_object()
    try:
        update_password(
            user,
            new_password=payload.get("new_password", ""),
            password_confirm=payload.get("password_confirm", ""),
        )
    except AuthError as err:
        if wants_json():
            return jsonify({"error": err.message, "field": err.field}), err.status_code
        return (
            render_template(
                "account/index.html",
                **_account_context(
                    editing_password=True,
                    password_step="update",
                    password_error=err.message,
                    password_error_field=err.field,
                ),
            ),
            err.status_code,
        )

    # Invalida a autorização temporária e renova a sessão atual com a instância real do User
    # (nunca o LocalProxy current_user) para revogar cookies antigos em outros dispositivos.
    session.pop(_PASSWORD_VERIFIED_SESSION_KEY, None)
    session.permanent = True
    session.setdefault("session_started_at", int(time.time()))
    keep_remembered = "remember_token" in request.cookies
    login_user(user, remember=keep_remembered)

    if wants_json():
        return jsonify({"status": "ok"}), 200

    flash("Senha atualizada com sucesso.", "success")
    return redirect(f"{url_for('account.index')}#informacoes")


@account_bp.post("/switch")
@login_required
def switch_account():
    # Encerra a sessão atual com proteção CSRF para permitir login com outra conta.
    logout_user()
    session.clear()
    if wants_json():
        return jsonify({"status": "ok", "next": url_for("auth.login")}), 200

    flash("Entre com a conta que deseja usar.", "info")
    return redirect(url_for("auth.login"))


@account_bp.post("/delete")
@login_required
def delete_account():
    rate_key = f"account_delete:user:{current_user.id}"
    if is_rate_limit_enabled() and auth_limiter.is_limited(
        rate_key, _PASSWORD_VERIFY_MAX_ATTEMPTS, _PASSWORD_VERIFY_WINDOW_SECONDS
    ):
        message = "Muitas tentativas incorretas. Aguarde alguns minutos e tente novamente."
        if wants_json():
            return jsonify({"error": message}), 429
        return (
            render_template(
                "account/index.html",
                **_account_context(deleting_account=True, delete_account_error=message),
            ),
            429,
        )

    payload = get_payload()
    user_id = current_user.id
    try:
        delete_user_account(current_user, payload.get("password", ""))
    except AuthError as err:
        if is_rate_limit_enabled():
            auth_limiter.record(rate_key, _PASSWORD_VERIFY_WINDOW_SECONDS)
        if wants_json():
            return jsonify({"error": err.message, "field": "password"}), err.status_code
        return (
            render_template(
                "account/index.html",
                **_account_context(deleting_account=True, delete_account_error=err.message),
            ),
            err.status_code,
        )

    if is_rate_limit_enabled():
        auth_limiter.reset(rate_key)

    invalidate_folder_cache(user_id)
    logout_user()
    session.clear()
    if wants_json():
        return jsonify({"status": "ok", "next": url_for("auth.login")}), 200

    flash("Sua conta foi excluída permanentemente.", "info")
    return redirect(url_for("auth.login"))
