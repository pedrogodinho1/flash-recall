import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Carrega variáveis do .env na raiz do projeto, quando existir.
load_dotenv(BASE_DIR / ".env")


class Config:
    # Chave usada pelo Flask para assinar cookies de sessão; em produção deve vir do .env.
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-production")

    # Banco SQLite salvo em instance/flash_recall.db por padrão, isolado do código-fonte.
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{(BASE_DIR / 'instance' / 'flash_recall.db').as_posix()}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
