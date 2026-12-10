import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DEV_SECRET_KEY = "dev-secret-key-change-in-production"

# Carrega variáveis do .env na raiz do projeto, quando existir.
load_dotenv(BASE_DIR / ".env")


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
