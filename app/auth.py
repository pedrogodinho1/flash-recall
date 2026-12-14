import time

from flask import Blueprint, current_app, flash, jsonify, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user
from flask_wtf.csrf import generate_csrf

from app.http_utils import (
    as_str,
    get_client_ip,
    get_payload,
    is_rate_limit_enabled,
    parse_bool,
    wants_json,
)
from app.services.auth_service import (
    MAX_NAME_LENGTH,
    MAX_PASSWORD_LENGTH,
    MIN_PASSWORD_LENGTH,
    AuthError,
    authenticate_user,
    find_user_by_email,
    generate_password_reset_token,
    is_safe_redirect_url,
    normalize_email,
    register_user,
    reset_user_password,
    serialize_user,
    validate_email,
    verify_password_reset_token,
)
from app.services.email_service import (
    EmailDeliveryError,
    is_email_configured,
    send_password_reset_email,
)
from app.services.rate_limiter import auth_limiter

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")

# Limites contra força bruta em login, abuso de cadastro e spam de recuperação de senha.
_LOGIN_WINDOW_SECONDS = 300
_LOGIN_MAX_PER_ACCOUNT = 10
_LOGIN_MAX_PER_IP = 30
_REGISTER_WINDOW_SECONDS = 900
_REGISTER_MAX_PER_IP = 15
_FORGOT_WINDOW_SECONDS = 900
_FORGOT_MAX_PER_IP = 10
_FORGOT_MAX_PER_EMAIL = 5
_RESET_WINDOW_SECONDS = 900
_RESET_MAX_PER_IP = 20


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

    ip_key = f"register:ip:{get_client_ip()}"
    if is_rate_limit_enabled() and auth_limiter.is_limited(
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
        if is_rate_limit_enabled():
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

    if is_rate_limit_enabled():
        auth_limiter.record(ip_key, _REGISTER_WINDOW_SECONDS)

    # Limpa qualquer estado anônimo anterior antes de iniciar sessão autenticada (anti-session fixation).
    session.clear()
    session.permanent = True
    session["session_started_at"] = int(time.time())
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

    ip = get_client_ip()
    ip_key = f"login:ip:{ip}"
    account_key = f"login:acct:{ip}:{normalized_email}"

    if is_rate_limit_enabled() and (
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
        if is_rate_limit_enabled():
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

    if is_rate_limit_enabled() and normalized_email:
        auth_limiter.reset(account_key)

    session.clear()
    session.permanent = True
    session["session_started_at"] = int(time.time())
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


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if current_user.is_authenticated:
        if wants_json():
            return jsonify({"user": serialize_user(current_user)}), 200
        return redirect(url_for("main.index"))

    expiration_minutes = max(1, int(current_app.config.get("PASSWORD_RESET_EXPIRATION_MINUTES") or 30))

    if request.method == "GET":
        if wants_json():
            return jsonify({"endpoint": "forgot-password", "fields": ["email"]}), 200
        return render_template("auth/forgot_password.html", form_data={})

    payload = get_payload()
    raw_email = as_str(payload.get("email", ""))

    try:
        normalized_email = validate_email(raw_email)
    except AuthError as err:
        if wants_json():
            return jsonify({"error": err.message, "field": err.field}), err.status_code
        return (
            render_template(
                "auth/forgot_password.html",
                error=err.message,
                error_field=err.field,
                form_data={"email": raw_email},
            ),
            err.status_code,
        )

    ip = get_client_ip()
    ip_key = f"forgot:ip:{ip}"
    email_key = f"forgot:email:{normalized_email}"

    if is_rate_limit_enabled() and (
        auth_limiter.is_limited(ip_key, _FORGOT_MAX_PER_IP, _FORGOT_WINDOW_SECONDS)
        or auth_limiter.is_limited(email_key, _FORGOT_MAX_PER_EMAIL, _FORGOT_WINDOW_SECONDS)
    ):
        message = "Muitas solicitações de recuperação de senha. Aguarde alguns minutos e tente novamente."
        if wants_json():
            return jsonify({"error": message}), 429
        return (
            render_template(
                "auth/forgot_password.html",
                error=message,
                form_data={"email": raw_email},
            ),
            429,
        )

    if is_rate_limit_enabled():
        auth_limiter.record(ip_key, _FORGOT_WINDOW_SECONDS)
        auth_limiter.record(email_key, _FORGOT_WINDOW_SECONDS)

    # Verifica configuração SMTP antes de consultar o usuário para não vazar se o e-mail existe.
    if not is_email_configured():
        error_msg = (
            "Não foi possível enviar o e-mail de redefinição no momento. "
            "Verifique a configuração SMTP ou tente novamente mais tarde."
        )
        if wants_json():
            return jsonify({"error": error_msg}), 503
        return (
            render_template(
                "auth/forgot_password.html",
                error=error_msg,
                form_data={"email": raw_email},
            ),
            503,
        )

    user = find_user_by_email(normalized_email)
    if user is not None:
        token = generate_password_reset_token(user, current_app.config["SECRET_KEY"])
        reset_url = url_for("auth.reset_password", token=token, _external=True)
        try:
            send_password_reset_email(
                to_email=user.email,
                user_name=user.name,
                reset_url=reset_url,
                expiration_minutes=expiration_minutes,
            )
        except EmailDeliveryError:
            current_app.logger.exception("Falha ao enviar e-mail de redefinição de senha.")
            error_msg = (
                "Não foi possível enviar o e-mail de redefinição no momento. "
                "Verifique a configuração SMTP ou tente novamente mais tarde."
            )
            if wants_json():
                return jsonify({"error": error_msg}), 503
            return (
                render_template(
                    "auth/forgot_password.html",
                    error=error_msg,
                    form_data={"email": raw_email},
                ),
                503,
            )

    # Mensagem neutra para não expor se um e-mail específico possui conta cadastrada.
    success_msg = (
        f"Se o e-mail informado estiver cadastrado, enviamos um link de redefinição de senha "
        f"(válido por {expiration_minutes} minutos). Verifique sua caixa de entrada e a pasta de spam."
    )
    if wants_json():
        return jsonify({"status": "ok", "message": success_msg}), 200

    return render_template(
        "auth/forgot_password.html",
        sent=True,
        success_message=success_msg,
        form_data={"email": ""},
    )


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token: str):
    expiration_minutes = max(1, int(current_app.config.get("PASSWORD_RESET_EXPIRATION_MINUTES") or 30))
    max_age_seconds = expiration_minutes * 60

    base_ctx = {
        "token": token,
        "min_password_length": MIN_PASSWORD_LENGTH,
        "max_password_length": MAX_PASSWORD_LENGTH,
    }

    if request.method == "POST":
        reset_ip_key = f"reset:ip:{get_client_ip()}"
        if is_rate_limit_enabled() and auth_limiter.is_limited(
            reset_ip_key, _RESET_MAX_PER_IP, _RESET_WINDOW_SECONDS
        ):
            rate_msg = "Muitas tentativas de redefinição de senha. Aguarde alguns minutos e tente novamente."
            if wants_json():
                return jsonify({"error": rate_msg}), 429
            return (
                render_template(
                    "auth/reset_password.html",
                    token_invalid=False,
                    error=rate_msg,
                    **base_ctx,
                ),
                429,
            )
        if is_rate_limit_enabled():
            auth_limiter.record(reset_ip_key, _RESET_WINDOW_SECONDS)

    user = verify_password_reset_token(
        token=token,
        secret_key=current_app.config["SECRET_KEY"],
        max_age_seconds=max_age_seconds,
    )

    if user is None:
        invalid_msg = (
            "Não foi possível concluir a troca de senha: este link de redefinição é inválido ou expirou. "
            "Solicite um novo link para continuar."
        )
        if wants_json():
            return jsonify({"error": invalid_msg}), 400
        return (
            render_template(
                "auth/reset_password.html",
                token_invalid=True,
                error=invalid_msg,
                **base_ctx,
            ),
            400,
        )

    if request.method == "GET":
        if wants_json():
            return jsonify({"valid": True}), 200
        return render_template("auth/reset_password.html", token_invalid=False, **base_ctx)

    payload = get_payload()
    try:
        reset_user_password(
            user=user,
            new_password=payload.get("password", ""),
            password_confirm=payload.get("password_confirm", ""),
        )
    except AuthError as err:
        failure_msg = f"Falha ao alterar a senha: {err.message}"
        if wants_json():
            return jsonify({"error": failure_msg, "field": err.field}), err.status_code
        return (
            render_template(
                "auth/reset_password.html",
                token_invalid=False,
                error=failure_msg,
                error_field=err.field,
                **base_ctx,
            ),
            err.status_code,
        )

    if current_user.is_authenticated:
        logout_user()
    session.clear()

    success_msg = "Senha alterada com sucesso! Agora você já pode entrar com sua nova senha."
    if wants_json():
        return jsonify({"status": "ok", "message": success_msg, "next": url_for("auth.login")}), 200

    flash(success_msg, "success")
    return redirect(url_for("auth.login"))
