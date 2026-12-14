import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DEV_SECRET_KEY = "dev-secret-key-change-in-production"

# Carrega variáveis do .env na raiz do projeto, quando existir.
load_dotenv(BASE_DIR / ".env")


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw.strip())
    except ValueError:
        return default


class Config:
    # Chave usada pelo Flask para assinar cookies de sessão e tokens CSRF; em produção deve vir do .env.
    SECRET_KEY = os.environ.get("SECRET_KEY", DEFAULT_DEV_SECRET_KEY)

    # Banco SQLite salvo em instance/flash_recall.db por padrão, isolado do código-fonte.
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{(BASE_DIR / 'instance' / 'flash_recall.db').as_posix()}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Limita o tamanho máximo de requisições (1 MB) para mitigar abuso de memória via POST gigante.
    MAX_CONTENT_LENGTH = 1 * 1024 * 1024
    RATE_LIMIT_ENABLED = True

    # Configurações SMTP nativas (smtplib + email.message) para envio de e-mails de redefinição de senha.
    MAIL_SMTP_HOST = os.environ.get("MAIL_SMTP_HOST", "").strip()
    MAIL_SMTP_PORT = _env_int("MAIL_SMTP_PORT", 587)
    MAIL_SMTP_USERNAME = os.environ.get("MAIL_SMTP_USERNAME", "").strip()
    MAIL_SMTP_PASSWORD = os.environ.get("MAIL_SMTP_PASSWORD", "")
    MAIL_USE_TLS = _env_bool("MAIL_USE_TLS", True)
    MAIL_USE_SSL = _env_bool("MAIL_USE_SSL", False)
    MAIL_FROM_EMAIL = os.environ.get("MAIL_FROM_EMAIL", "").strip()
    MAIL_FROM_NAME = os.environ.get("MAIL_FROM_NAME", "Flash Recall").strip() or "Flash Recall"
    MAIL_TIMEOUT = _env_int("MAIL_TIMEOUT", 10)
    PASSWORD_RESET_EXPIRATION_MINUTES = _env_int("PASSWORD_RESET_EXPIRATION_MINUTES", 30)

    # Cookies endurecidos contra XSS (HttpOnly) e CSRF (SameSite=Lax).
    # Secure só é ativado em produção (HTTPS) para não bloquear o login em localhost.
    _IS_PRODUCTION = os.environ.get("FLASK_ENV") == "production"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _IS_PRODUCTION
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_SECURE = _IS_PRODUCTION
    REMEMBER_COOKIE_DURATION = timedelta(days=14)
